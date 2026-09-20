"""路径与文件的状态校验，供 FieldRow.validate 使用。"""

from __future__ import annotations

import os
from pathlib import Path

from ..core import datastore
from ..core.discovery import count_images
from ..core.utils import human_size
from ..i18n import tr

IMAGE_FILTER = "图片 (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)"
TABLE_FILTER = "表格 (*.csv *.tsv *.txt);;所有文件 (*)"
TEXT_FILTER = "文本 (*.txt *.tsv *.csv);;所有文件 (*)"
MODEL_FILTER = "PyTorch 权重 (*.pt *.pth);;所有文件 (*)"


def check_dir(path: str, extensions: tuple[str, ...] | None = None) -> tuple[str, str]:
    folder = Path(path).expanduser()
    if not folder.exists():
        return "error", tr("目录不存在")
    if not folder.is_dir():
        return "error", tr("不是目录")
    if extensions:
        count = count_images(folder, extensions)
        if count == 0:
            return "warn", tr("未找到图片")
        return "ok", tr("{count} 张图片").format(count=count)
    return "ok", tr("目录存在")


def check_image_dir(path: str) -> tuple[str, str]:
    return check_dir(path, ("jpg", "jpeg", "png", "tif", "tiff", "bmp"))


def check_file(path: str, expect_suffixes: tuple[str, ...] = ()) -> tuple[str, str]:
    target = Path(path).expanduser()
    if not target.exists():
        return "error", tr("文件不存在")
    if not target.is_file():
        return "error", tr("不是文件")
    if expect_suffixes and target.suffix.lower() not in expect_suffixes:
        return "warn", tr("扩展名 {suffix} 不常见").format(suffix=target.suffix)
    return "ok", tr("已加载 · {size}").format(size=human_size(target.stat().st_size))


def check_table(path: str) -> tuple[str, str]:
    target = Path(path).expanduser()
    if not target.exists():
        return "error", tr("文件不存在")
    if target.stat().st_size == 0:
        return "error", tr("文件为空")
    return "ok", tr("已加载 · {size}").format(size=human_size(target.stat().st_size))


def check_output_file(path: str) -> tuple[str, str]:
    """输出文件：父目录要存在（或可创建），且不能同名占用一个目录。"""
    target = Path(path).expanduser()
    if target.is_dir():
        return "error", tr("这是一个目录，请指定文件名")
    parent = target.parent
    if not parent.exists():
        return "warn", tr("目录不存在，运行时会自动创建")
    if not os.access(parent, os.W_OK):
        return "error", tr("目录不可写")
    if target.exists():
        return "ok", tr("将覆盖该文件")
    return "ok", tr("将写入该文件")


def check_model(path: str) -> tuple[str, str]:
    return check_file(path, (".pt", ".pth"))


def check_asset(path: str) -> tuple[str, str]:
    """随软件安装的内置数据：显示「软件自带」，用户自定义文件则照常显示已加载。"""
    target = Path(path).expanduser()
    if not target.exists():
        return "error", tr("文件不存在")
    if datastore.is_builtin(target):
        return "ok", tr("软件自带 · {size}").format(size=human_size(target.stat().st_size))
    return check_table(path)


def check_gwas(path: str) -> tuple[str, str]:
    target = Path(path).expanduser()
    if not target.exists():
        return "error", tr("文件不存在")
    return "ok", tr("已加载 · {size}").format(size=human_size(target.stat().st_size))
