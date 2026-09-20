#!/usr/bin/env python3
"""从矢量源生成各平台图标。

* macOS：``build/assets/GenoPhe3D.icns``（直接写 ICNS 容器，不依赖 iconutil）
* Windows：``build/assets/GenoPhe3D.ico``（Pillow，多尺寸）
* 通用：``build/assets/GenoPhe3D-1024.png``

用法::

    python packaging/make_icons.py
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SVG = REPO / "genophe3d" / "resources" / "icons" / "app_icon.svg"
OUT = REPO / "build" / "assets"


def render_pngs() -> dict[int, Path]:
    """用 Qt 把 SVG 渲染成多个尺寸的 PNG。"""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    renderer = QSvgRenderer(QByteArray(SVG.read_bytes()))
    if not renderer.isValid():
        raise SystemExit(f"图标 SVG 无法解析：{SVG}")

    OUT.mkdir(parents=True, exist_ok=True)
    results: dict[int, Path] = {}
    for size in (16, 32, 64, 128, 256, 512, 1024):
        image = QImage(size, size, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing, True)
        renderer.render(painter)
        painter.end()
        target = OUT / f"GenoPhe3D-{size}.png"
        image.save(str(target))
        results[size] = target
    del app
    return results


#: ICNS 中每种图标类型对应的像素尺寸
ICNS_TYPES: tuple[tuple[bytes, int], ...] = (
    (b"icp4", 16),
    (b"icp5", 32),
    (b"icp6", 64),
    (b"ic07", 128),
    (b"ic08", 256),
    (b"ic09", 512),
    (b"ic10", 1024),
    (b"ic11", 32),   # 16x16@2x
    (b"ic12", 64),   # 32x32@2x
    (b"ic13", 256),  # 128x128@2x
    (b"ic14", 512),  # 256x256@2x
)


def make_icns(pngs: dict[int, Path]) -> Path | None:
    """生成 macOS .icns。

    ICNS 就是「类型 + 长度 + PNG 数据」的简单容器，这里直接写出，
    既避免依赖 macOS 的 ``iconutil``（部分环境不可用），也方便在其它平台构建。
    """
    entries: list[bytes] = []
    for type_code, size in ICNS_TYPES:
        source = pngs.get(size)
        if source is None:
            continue
        data = source.read_bytes()
        entries.append(type_code + struct.pack(">I", len(data) + 8) + data)

    body = b"".join(entries)
    target = OUT / "GenoPhe3D.icns"
    target.write_bytes(b"icns" + struct.pack(">I", len(body) + 8) + body)
    return target


def make_ico(pngs: dict[int, Path]) -> Path | None:
    """生成 Windows .ico（需要 Pillow）。"""
    try:
        from PIL import Image
    except ImportError:
        return None
    target = OUT / "GenoPhe3D.ico"
    base = Image.open(pngs[256]).convert("RGBA")
    base.save(target, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return target


def main() -> int:
    pngs = render_pngs()
    print(f"PNG: {', '.join(str(p) for p in pngs.values())}")
    icns = make_icns(pngs)
    print(f"ICNS: {icns or '跳过（非 macOS 或缺少 iconutil）'}")
    ico = make_ico(pngs)
    print(f"ICO: {ico or '跳过（缺少 Pillow）'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
