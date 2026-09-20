"""内置矢量图标。

图标取自 `Lucide <https://lucide.dev>`_（ISC 许可），源文件内嵌在
``genophe3d/resources/icons/lucide/``（24×24、2px 描边、圆角端点），渲染时
按需要着色，不依赖系统字体，也不增加运行时依赖。

界面代码用语义化的名字调用（``icon("folder-open")``、``pixmap("dna", 16)``），
:data:`_ALIASES` 保留早期手写图标的名字，老调用点无需改动。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..core import runtime
from .theme import COLORS

#: 图标资源目录名
ICON_DIR_NAME = "lucide"
#: 找不到名字时使用的兜底图标
FALLBACK_ICON = "info"

#: 找不到图标文件时使用的内联应用图标（与 resources/icons/app_icon.svg 同一设计：
#: 左侧 DNA 双螺旋 = 基因型，右侧贝壳生长纹色带 = 照片分割出的颜色表型）
_APP_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#1B8496"/>
      <stop offset="0.55" stop-color="#12606E"/>
      <stop offset="1" stop-color="#0A3F4A"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="124" height="124" rx="29" fill="url(#g)"/>
  <g stroke="none">
    <path d="M81.9 96.9 L101.8 95.5 A64 64 0 0 0 42.5 36.2 L41.1 56.1 A44 44 0 0 1 81.9 96.9 Z"
          fill="#F2CE8F"/>
    <path d="M63.9 97.3 L77.8 95.8 A40 40 0 0 0 43.6 60.4 L41.6 74.3 A26 26 0 0 1 63.9 97.3 Z"
          fill="#B4703F"/>
    <path d="M49.9 98.3 L59.8 96.9 A22 22 0 0 0 43.3 78.6 L40.9 88.4 A12 12 0 0 1 49.9 98.3 Z"
          fill="#9BDCE8"/>
  </g>
  <g fill="none" stroke="#EAF7F9" stroke-linecap="round" stroke-width="4">
    <path d="M30 46 Q 42 54 30 62 Q 18 70 30 78 Q 42 86 30 94 Q 18 102 30 110"/>
    <path d="M30 46 Q 18 54 30 62 Q 42 70 30 78 Q 18 86 30 94 Q 42 102 30 110"/>
  </g>
</svg>
"""

#: 历史名称 → Lucide 名称。早期图标是手写 SVG，名字与新图标不完全一致。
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


@lru_cache(maxsize=1)
def _bodies() -> dict[str, str]:
    """读取所有图标 SVG，去掉外层 ``<svg>`` 只保留图形本身。"""
    bodies: dict[str, str] = {}
    directory = icon_dir()
    if not directory.is_dir():
        return bodies
    for path in sorted(directory.glob("*.svg")):
        try:
            text = path.read_text(encoding="utf-8")
            start = text.index("<svg")
            body = text[text.index(">", start) + 1 : text.rindex("</svg>")]
        except (OSError, ValueError):  # pragma: no cover - 资源损坏时跳过
            continue
        bodies[path.stem] = " ".join(body.split())
    return bodies


def available() -> tuple[str, ...]:
    """当前可用的图标名称（按字母序）。"""
    return tuple(sorted(_bodies()))


def _body(name: str) -> str:
    bodies = _bodies()
    return bodies.get(_ALIASES.get(name, name)) or bodies.get(FALLBACK_ICON, "")


def svg_bytes(
    name: str,
    color: str | None = None,
    stroke_width: float = 2.0,
    filled: bool = False,
) -> bytes:
    """生成着色后的 SVG 字节串。

    ``filled=True`` 时整枚图标实心填充（用于主按钮上的「开始 / 运行」类图标）。
    """
    paint = COLORS.text if color is None else color
    body = _body(name).replace("currentColor", paint)
    shapes = f'fill="{paint}" stroke="{paint}"' if filled else 'fill="none"'
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'width="24" height="24" {shapes} stroke="{paint}" '
        f'stroke-width="{stroke_width:g}" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</svg>"
    )
    return svg.encode("utf-8")


def pixmap(
    name: str,
    size: int = 20,
    color: str | None = None,
    ratio: float = 2.0,
    stroke_width: float = 2.0,
    filled: bool = False,
) -> QPixmap:
    """渲染一枚图标为 QPixmap（默认 2 倍分辨率，高分屏不糊）。"""
    renderer = QSvgRenderer(QByteArray(svg_bytes(name, color, stroke_width, filled)))
    physical = max(1, int(round(size * ratio)))
    pix = QPixmap(physical, physical)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, physical, physical))
    painter.end()
    pix.setDevicePixelRatio(ratio)
    return pix


@lru_cache(maxsize=512)
def icon(
    name: str,
    color: str | None = None,
    size: int = 20,
    stroke_width: float = 2.0,
    filled: bool = False,
) -> QIcon:
    """按名称取一枚 QIcon。"""
    return QIcon(pixmap(name, size=size, color=color, stroke_width=stroke_width, filled=filled))


def app_icon_svg() -> bytes:
    """应用程序图标（优先用随程序分发的 SVG，缺失时回退到内联副本）。"""
    path = runtime.resources_dir() / "icons" / "app_icon.svg"
    try:
        return path.read_bytes()
    except OSError:
        return _APP_ICON_SVG.encode("utf-8")


@lru_cache(maxsize=1)
def app_icon() -> QIcon:
    """应用程序图标（多尺寸）。"""
    renderer = QSvgRenderer(QByteArray(app_icon_svg()))
    result = QIcon()
    for size in (16, 32, 64, 128, 256, 512):
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        renderer.render(painter)
        painter.end()
        result.addPixmap(pix)
    return result


@lru_cache(maxsize=8)
def app_icon_pixmap(size: int = 64) -> QPixmap:
    """应用程序图标的单个尺寸位图（对话框页眉用）。"""
    renderer = QSvgRenderer(QByteArray(app_icon_svg()))
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    return pix
