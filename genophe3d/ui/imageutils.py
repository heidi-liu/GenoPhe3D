"""图像加载工具：把分割结果裁剪到实际内容区域，避免大量空白边框。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap

#: 与背景色差异小于该值视为背景
TRIM_TOLERANCE = 14
#: 裁剪时保留的边距（像素）
TRIM_PADDING = 6


def _content_bounds(array: np.ndarray, background: np.ndarray) -> tuple[int, int, int, int] | None:
    """返回 (x0, y0, x1, y1)（不含端点）；全为背景时返回 None。"""
    diff = np.abs(array.astype(np.int16) - background.astype(np.int16)).max(axis=2)
    mask = diff > TRIM_TOLERANCE
    rows = np.flatnonzero(mask.any(axis=1))
    if rows.size == 0:
        return None
    columns = np.flatnonzero(mask.any(axis=0))
    return int(columns[0]), int(rows[0]), int(columns[-1]) + 1, int(rows[-1]) + 1


def trim_image(image: QImage) -> QImage:
    """裁掉与四角背景色一致的边框。"""
    if image.isNull():
        return image
    converted = image.convertToFormat(QImage.Format_RGB32)
    width, height = converted.width(), converted.height()
    if width < 8 or height < 8:
        return image

    step = 2 if max(width, height) > 1200 else 1
    if step > 1:
        sampled = converted.scaled(
            max(1, width // step), max(1, height // step),
            Qt.IgnoreAspectRatio, Qt.FastTransformation,
        )
    else:
        sampled = converted
    ptr = sampled.constBits()
    bytes_per_line = sampled.bytesPerLine()
    array = np.frombuffer(ptr, dtype=np.uint8, count=bytes_per_line * sampled.height())
    array = array.reshape(sampled.height(), bytes_per_line // 4, 4)[:, : sampled.width(), :3]

    corners = np.stack([
        array[2, 2], array[2, -3], array[-3, 2], array[-3, -3],
    ])
    background = np.median(corners, axis=0)
    bounds = _content_bounds(array, background)
    if bounds is None:
        return image

    x0, y0, x1, y1 = (value * step for value in bounds)
    padding = TRIM_PADDING
    x0 = max(0, x0 - padding)
    y0 = max(0, y0 - padding)
    x1 = min(width, x1 + padding)
    y1 = min(height, y1 + padding)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return image
    if (x1 - x0) * (y1 - y0) > 0.985 * width * height:
        return image
    return image.copy(x0, y0, x1 - x0, y1 - y0)


@lru_cache(maxsize=128)
def load_pixmap(path: str, mtime: float, trim: bool = True) -> QPixmap:
    """读取图片（结果按修改时间缓存，避免重复解码）。"""
    image = QImage(path)
    if image.isNull():
        return QPixmap()
    if trim:
        image = trim_image(image)
    return QPixmap.fromImage(image)


def pixmap_for(path: str | Path | None, trim: bool = True) -> QPixmap:
    if not path:
        return QPixmap()
    target = Path(path)
    try:
        mtime = target.stat().st_mtime
    except OSError:
        return QPixmap()
    return load_pixmap(str(target), mtime, trim)
