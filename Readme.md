# 字幕查找工具

## 1.主要功能

1. 通过迅雷影音接口查询字幕。

2. 支持命名文件夹并打开。

3. 查询字幕时，如果将 Everything.exe 加入的系统路径里，可以同步本地查询。

4. 勾选「番号」后点击「查询字幕」或在片名框按回车，同时通过本地代理 `http://127.0.0.1:7890` 查询 JavBus。成功时回填「番号 影片名称 演员甲 演员乙」：先去掉网页标题开头重复的番号、演员姓名和英文前缀，再保留汉字及非开头的英文字母，最多 25 个字符。过滤后不足 5 个字符时，取去掉上述内容后、尚未过滤假名的片名前 5 个字符；原片名不足 5 个字符时保留已有字符。演员姓名不做过滤，按页面顺序最多保留两位，缺失项省略。

   若网站要求成年确认，程序会通过同一个代理打开独立的 Edge 或 Chrome 窗口。符合所在地法定成年年龄时，在 JavBus 网页勾选「我已經成年」并点「確認」；影片页打开后，程序自动回填并关闭该窗口，无需复制 Cookie。本次运行期间，后续查询优先复用验证状态在后台进行，只有网站再次要求确认才会弹窗。关闭验证窗口、等待超时或查询失败都会保留原输入，不影响字幕查询。首次配置时运行 `uv sync --locked` 安装依赖；无需额外下载浏览器，电脑上有 Edge 或 Chrome 即可。

## 2. 打包命令

- 生成单文件格式（pyinstaller）
  `pyinstaller -i liug.ico -F -w subtitle_downloader.py --clean -n 字幕查询工具-liug`

- 生成文件夹格式（pyinstaller）
  `uv run --locked --group build python -m PyInstaller -i liug.ico --onedir -w subtitle_downloader.py --clean -n "字幕查询工具-liug"`
  打包后运行 `dist/字幕查询工具-liug/字幕查询工具-liug.exe`；分发时请保留整个目录（含 `_internal`）。JavBus 验证仍使用电脑上安装的 Edge 或 Chrome。

- 生成单文件格式（Nuitka --onefile自动压缩）
  
  `python -m nuitka --mingw64 --onefile --lto=yes --show-progress --output-dir=dist --remove-output --plugin-enable=tk-inter --windows-console-mode=disable --windows-icon-from-ico=liug.ico subtitle_downloader.py`

- 生成单文件格式（Nuitka --使用upx 压缩）
  
  `python -m nuitka --mingw64 --onefile --onefile-no-compression --plugin-enable=upx --lto=yes --show-progress --output-dir=dist --remove-output --plugin-enable=tk-inter --windows-console-mode=disable --windows-icon-from-ico=liug.ico subtitle_downloader.py`

## 3. 作者

- [liugngg (GitHub地址)](https://github.com/liugngg)
