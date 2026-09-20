"""通用小工具。"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
from pathlib import Path

import pandas as pd


def human_size(num_bytes: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(num_bytes)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def fmt_float(value: float | None, digits: int = 2) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return "—"


def fmt_int(value: float | None) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "—"
    try:
        return f"{int(round(float(value))):,}"
    except (TypeError, ValueError):
        return "—"


def ensure_dir(path: str | Path) -> Path:
    target = Path(path).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    return target


def reveal_in_file_manager(path: str | Path) -> None:
    """在系统文件管理器中定位文件/目录。"""
    target = Path(path).expanduser()
    if not target.exists():
        target = target.parent
    system = platform.system()
    try:
        if system == "Darwin":
            if target.is_dir():
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["open", "-R", str(target)])
        elif system == "Windows":
            if target.is_dir():
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["explorer", "/select,", str(target)])
        else:
            opener = "xdg-open"
            subprocess.Popen([opener, str(target)])
    except Exception:  # pragma: no cover - 仅在无桌面环境时触发
        pass


def open_with_default_app(path: str | Path) -> None:
    """用系统默认程序打开文件（如 CSV、PDF、图片）。"""
    target = Path(path).expanduser()
    if not target.exists():
        return
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.Popen(["open", str(target)])
        elif system == "Windows":
            os.startfile(str(target))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(target)])
    except Exception:  # pragma: no cover
        pass


def default_font_family() -> str:
    """按平台选择界面字体。"""
    system = platform.system()
    if system == "Darwin":
        return "PingFang SC"
    if system == "Windows":
        return "Microsoft YaHei UI"
    return "Noto Sans CJK SC"


def default_mono_family() -> str:
    system = platform.system()
    if system == "Darwin":
        return "SF Mono"
    if system == "Windows":
        return "Consolas"
    return "DejaVu Sans Mono"


def executable_python() -> str:
    """当前解释器路径（用于启动分析子进程）。"""
    return sys.executable or "python3"


def shorten_path(path: str | Path, max_chars: int = 64) -> str:
    text = str(path)
    if len(text) <= max_chars:
        return text
    head = max(12, max_chars // 3)
    tail = max(12, max_chars - head - 3)
    return f"{text[:head]}…{text[-tail:]}"
