"""Semantic desktop icons rendered from theSVG Glass assets."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

from ..core import runtime
from .theme import COLORS

#: 图标资源目录名
ICON_DIR_NAME = "glass"
#: 找不到名字时使用的兜底图标
FALLBACK_ICON = "info"

#: 历史名称到图标资源名称的映射。
_ALIASES: dict[str, str] = {
    "refresh": "refresh-cw",
    "external": "external-link",
    "close": "x",
    "alert": "triangle-alert",
    "check-circle": "circle-check",
    "error": "circle-alert",
    "sliders": "sliders-horizontal",
    "folder": "folder-open",
    "time": "clock",
    "zoom": "zoom-in",
    "spark": "sparkles",
    "chart": "chart-column",
    "grid": "grid-3x3",
}


def icon_dir() -> Path:
    """图标资源目录（源码运行与打包运行都由 runtime 统一解析）。"""
    return runtime.resources_dir() / "icons" / ICON_DIR_NAME


def available() -> tuple[str, ...]:
    return tuple(sorted(path.stem for path in icon_dir().glob("*.png")))


@lru_cache(maxsize=768)
def pixmap(
    name: str,
    size: int = 20,
    color: str | None = None,
    ratio: float = 2.0,
) -> QPixmap:
    """Tint the rasterised masks without modifying their glass opacity."""
    directory = icon_dir()
    source = directory / f"{_ALIASES.get(name, name)}.png"
    if not source.is_file():
        source = directory / f"{FALLBACK_ICON}.png"
    physical = max(1, round(size * ratio))
    result = QPixmap(str(source)).scaled(
        physical, physical, Qt.KeepAspectRatio, Qt.SmoothTransformation
    )
    if not result.isNull():
        painter = QPainter(result)
        painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
        painter.fillRect(result.rect(), QColor(color or COLORS.text))
        painter.end()
        result.setDevicePixelRatio(ratio)
    return result


@lru_cache(maxsize=512)
def icon(
    name: str,
    color: str | None = None,
    size: int = 20,
) -> QIcon:
    """按名称取一枚 QIcon。"""
    return QIcon(pixmap(name, size=size, color=color))


def transformed_pixmap(
    base: QPixmap,
    *,
    canvas_size: int,
    scale: float = 1.0,
    angle: float = 0.0,
    ratio: float = 2.0,
) -> QPixmap:
    """Render *base* centered on a *canvas_size* transparent canvas with scale/rotation."""
    physical = max(1, round(canvas_size * ratio))
    canvas = QPixmap(physical, physical)
    canvas.fill(Qt.transparent)
    canvas.setDevicePixelRatio(ratio)
    if not base.isNull():
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        center = canvas_size / 2.0
        painter.translate(center, center)
        if angle:
            painter.rotate(angle)
        if scale != 1.0:
            painter.scale(scale, scale)
        logical_w = base.width() / max(1.0, base.devicePixelRatio())
        logical_h = base.height() / max(1.0, base.devicePixelRatio())
        painter.drawPixmap(round(-logical_w / 2.0), round(-logical_h / 2.0), base)
        painter.end()
    return canvas


@lru_cache(maxsize=1)
def app_icon() -> QIcon:
    """Use the same source image for the window, sidebar and dialogs."""
    return QIcon(str(runtime.resources_dir() / "icons" / "app_icon.png"))


@lru_cache(maxsize=8)
def app_icon_pixmap(size: int = 64) -> QPixmap:
    """Return the brand mark at double resolution for high-DPI displays."""
    source = runtime.resources_dir() / "icons" / "app_icon.png"
    result = QPixmap(str(source)).scaled(
        size * 2, size * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation
    )
    result.setDevicePixelRatio(2.0)
    return result
