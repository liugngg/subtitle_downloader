import re
from threading import Lock
from time import monotonic
from unicodedata import category, name as unicode_name
from urllib.parse import quote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import Error as BrowserError, TimeoutError as BrowserTimeout, sync_playwright


JAVBUS_URL = "https://www.javbus.com"
JAVBUS_PROXY = "http://127.0.0.1:7890"
VERIFY_PATH = "/doc/driver-verify"
REQUEST_TIMEOUT = (3, 8)
DETAIL_SELECTOR = ".movie .info"
VERIFICATION_TIMEOUT = 180
ENGLISH_LETTERS = r"A-Za-zＡ-Ｚａ-ｚ"


class JavBusError(Exception):
    pass


def _number_key(number):
    return re.sub(r"[-_\s]", "", number).upper()


def _clean_title(title, actors):
    if actors:
        names = "|".join(re.escape(actor) for actor in sorted(actors, key=len, reverse=True))
        title = re.sub(names, "", title, flags=re.IGNORECASE)
    for index, character in enumerate(title):
        if not (character.isspace() or category(character).startswith("P")
                or re.fullmatch(f"[{ENGLISH_LETTERS}]", character)):
            title = title[index:].rstrip()
            break
    else:
        return ""

    filtered = "".join(
        character for character in title
        if re.fullmatch(f"[{ENGLISH_LETTERS}]", character)
        or character == "〇" or unicode_name(character, "").startswith(
            ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
        )
    )
    filtered = re.sub(f"^[{ENGLISH_LETTERS}]+", "", filtered)
    return filtered[:25] if len(filtered) >= 5 else title[:5]


def _parse_movie(html, number):
    soup = BeautifulSoup(html, "html.parser")
    movie_info = soup.select_one(DETAIL_SELECTOR)
    if movie_info is None:
        raise JavBusError("未找到影片资料")

    number_label = next(
        (label for label in movie_info.select(".header")
         if label.get_text(strip=True).rstrip(":：") in ("識別碼", "识别码")),
        None,
    )
    number_value = number_label.find_next_sibling("span") if number_label else None
    if number_value is None or _number_key(number_value.get_text(strip=True)) != _number_key(number):
        raise JavBusError("页面番号不匹配")

    heading = soup.select_one(".container > h3")
    if heading is None:
        raise JavBusError("未找到影片名称")

    actors = []
    for actor_link in soup.select("a.avatar-box[href], .star-name a[href]"):
        if not urlsplit(actor_link["href"]).path.startswith("/star/"):
            continue
        actor = actor_link.get_text().strip()
        if actor and actor not in actors:
            actors.append(actor)

    title = heading.get_text(" ", strip=True)
    number_pattern = r"[-_\s]*".join(map(re.escape, _number_key(number)))
    title = re.sub(rf"^{number_pattern}(?!\d)", "", title, count=1, flags=re.IGNORECASE)
    clean_title = _clean_title(title, actors)
    if not clean_title and not actors:
        raise JavBusError("没有可回填的片名或演员")
    return " ".join(part for part in (number, clean_title, *actors[:2]) if part)


class JavBusClient:
    def __init__(self):
        self._session = requests.Session()
        self._session.trust_env = False
        self._session.proxies.update({"http": JAVBUS_PROXY, "https": JAVBUS_PROXY})
        self._lock = Lock()
        self._browser_state = None

    def _request_page(self, url):
        for _redirect in range(6):
            address = urlsplit(url)
            if (address.scheme, address.netloc) != ("https", "www.javbus.com"):
                raise JavBusError("JavBus 返回了站外地址，已停止查询")
            response = self._session.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=False)
            if not response.is_redirect:
                return response
            url = urljoin(url, response.headers["Location"])
        raise JavBusError("JavBus 跳转次数过多")

    def _lookup_in_browser(self, movie_url, number, cancelled, notify, *, headless):
        try:
            with sync_playwright() as playwright:
                for channel in ("msedge", "chrome"):
                    try:
                        browser = playwright.chromium.launch(
                            channel=channel, headless=headless, proxy={"server": JAVBUS_PROXY}, timeout=10000,
                        )
                        break
                    except BrowserError:
                        continue
                else:
                    raise JavBusError("无法打开验证浏览器，请检查 Edge 或 Chrome 是否已安装")

                try:
                    if cancelled.is_set():
                        return None
                    context = browser.new_context(storage_state=self._browser_state)
                    page = context.new_page()
                    response = page.goto(movie_url, wait_until="domcontentloaded", timeout=20000)
                    if response is not None and response.status == 404:
                        raise JavBusError("未找到该番号")
                    deadline = monotonic() + VERIFICATION_TIMEOUT
                    detail = page.locator(DETAIL_SELECTOR).first
                    if headless:
                        if urlsplit(page.url).path == VERIFY_PATH:
                            return None
                        return self._read_browser_movie(page, context, movie_url, number, cancelled)
                    if urlsplit(page.url).path == VERIFY_PATH:
                        notify("请在 JavBus 网页完成成年确认，程序将自动继续")
                    while not cancelled.is_set() and monotonic() < deadline:
                        if page.is_closed():
                            raise JavBusError("验证窗口已关闭，保留原片名")
                        try:
                            detail.wait_for(state="attached", timeout=500)
                        except BrowserTimeout:
                            continue
                        return self._read_browser_movie(page, context, movie_url, number, cancelled)
                    if not cancelled.is_set():
                        raise JavBusError("等待网页确认超时，保留原片名")
                    return None
                finally:
                    browser.close()
        except BrowserTimeout:
            raise JavBusError("浏览器加载 JavBus 超时，请检查代理连接") from None
        except BrowserError:
            raise JavBusError("验证窗口已关闭或无法连接 JavBus，保留原片名") from None

    def _read_browser_movie(self, page, context, movie_url, number, cancelled):
        if cancelled.is_set():
            return None
        address = urlsplit(page.url)
        if (address.scheme, address.netloc, address.path) != (
            "https", "www.javbus.com", urlsplit(movie_url).path,
        ):
            raise JavBusError("浏览器未返回原影片页，保留原片名")
        result = _parse_movie(page.content(), number)
        self._browser_state = context.storage_state()
        return result

    def lookup_movie(self, number, cancelled, notify):
        with self._lock:
            if cancelled.is_set():
                return None
            movie_url = f"{JAVBUS_URL}/{quote(number, safe='')}"
            if self._browser_state is not None:
                result = self._lookup_in_browser(movie_url, number, cancelled, notify, headless=True)
                if result is not None:
                    return result
            else:
                response = self._request_page(movie_url)
                if urlsplit(response.url).path != VERIFY_PATH:
                    if response.status_code == 404:
                        raise JavBusError("未找到该番号")
                    response.raise_for_status()
                    return _parse_movie(response.content, number)
            if cancelled.is_set():
                return None
            notify("正在打开 JavBus 网页，请在网页上完成成年确认")
            return self._lookup_in_browser(movie_url, number, cancelled, notify, headless=False)
