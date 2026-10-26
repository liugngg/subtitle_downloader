# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 运行与开发

使用 uv 管理依赖（Python 3.12）：

```bash
# 安装依赖
uv sync

# 运行主程序
uv run python subtitle_downloader.py
```

## 打包发布

```bash
# PyInstaller 单文件
pyinstaller -i liug.ico -F -w subtitle_downloader.py --clean -n 字幕查询工具-liug

# PyInstaller 文件夹格式（uv 环境）
uv run python -m PyInstaller -i liug.ico --onedir -w subtitle_downloader.py --clean -n "字幕查询工具-liug"

# Nuitka 单文件（自动压缩）
python -m nuitka --mingw64 --onefile --lto=yes --show-progress --output-dir=dist --remove-output --plugin-enable=tk-inter --windows-console-mode=disable --windows-icon-from-ico=liug.ico subtitle_downloader.py

# Nuitka 单文件（UPX 压缩）
python -m nuitka --mingw64 --onefile --onefile-no-compression --plugin-enable=upx --lto=yes --show-progress --output-dir=dist --remove-output --plugin-enable=tk-inter --windows-console-mode=disable --windows-icon-from-ico=liug.ico subtitle_downloader.py
```

## 架构概览

整个主版本是单文件应用（`subtitle_downloader.py`），只有一个类 `SubtitleDownloaderFrame`，继承自 `ttkbootstrap.Window`。

**字幕查询流程**：`on_search()` → 后台线程 `_search_thread()` → 调用迅雷字幕 API → `self.after(0, ...)` 回调主线程更新 UI。所有 UI 更新必须通过 `self.after()` 派发，不能在后台线程直接操作控件。

**API**：`http://api-shoulei-ssl.xunlei.com/oracle/subtitle?name=<URL编码的片名>`，返回 JSON，`code==0` 时 `data` 字段为字幕列表。

**番号解析**：`_match_av()` 用正则从片名中提取 AV 番号（支持有码/FC2）。勾选"番号"时，查询和目录命名均使用提取后的番号。

**目录命名规则**：`{番号}-{标记} {其余片名}`，标记组合为 `4K` / `La`（LADA）/ `L`（流出）/ `E`（增强）/ `Z`（自译）/ `C`（中字）。

**可选依赖**：
- `pywin32`：打开目录时复用已有 Explorer 窗口而非新开；缺失时回退到 `os.startfile()`。
- `Everything.exe`（需在系统 PATH）：查询字幕时同步触发本地文件搜索。

## 目录结构

- `subtitle_downloader.py` — 当前主版本（ttkbootstrap GUI）
- `wxPyton版本/` — 历史版本，基于 wxPython + wxFormBuilder（`my_mainform.py` 为 wxFormBuilder 自动生成的布局，`subtitle_downloader.py` 为业务逻辑），仅作参考，不再维护。
