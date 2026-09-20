#!/usr/bin/env python3
"""生成 GenoPhe3D 应用图标（矢量 SVG）。

设计：左侧 DNA 双螺旋代表「基因型 Genotype」，右侧三层扇形色带代表
「鲍鱼贝壳的生长纹颜色（表型 Phenotype，L*a*b* 颜色）」，两者共同构成
「基因型 × 表型三维分析」的品牌标识。背景沿用界面的品牌青色渐变。

输出：``genophe3d/resources/icons/app_icon.svg``（再由 ``make_icons.py``
渲染成 PNG / ICNS / ICO）。
"""

from __future__ import annotations

import math
from pathlib import Path


REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "genophe3d" / "resources" / "icons" / "app_icon.svg"


def _helix(cx: float, y0: float, y1: float, amp: float, turns: float, n: int = 90):
    """返回两条正弦链的 path d 与横档坐标（DNA 双螺旋）。"""
    pts: list[tuple[float, float, float]] = []
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        ph = math.pi / 2 + 2 * math.pi * turns * t
        pts.append((cx - amp * math.cos(ph), cx + amp * math.cos(ph), y))
    d1 = "M " + " L ".join(f"{xl:.2f} {y:.2f}" for xl, _, y in pts)
    d2 = "M " + " L ".join(f"{xr:.2f} {y:.2f}" for _, xr, y in pts)
    rungs: list[tuple[float, float, float]] = []
    for k in range(1, 2 * int(turns) + 2):
        ph = math.pi * k
        t = (ph - math.pi / 2) / (2 * math.pi * turns)
        if t < 0 or t > 1:
            continue
        y = y0 + (y1 - y0) * t
        xl = cx - amp * math.cos(ph)
        xr = cx + amp * math.cos(ph)
        rungs.append((min(xl, xr), max(xl, xr), y))
    return d1, d2, rungs


def _pt(px: float, py: float, r: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return px + r * math.cos(a), py + r * math.sin(a)


def _annulus(px: float, py: float, r_in: float, r_out: float, a0: float, a1: float) -> str:
    """环形扇区（屏幕坐标，角度 0=右、90=下、180=左、270=上）。"""
    o0 = _pt(px, py, r_out, a0)
    o1 = _pt(px, py, r_out, a1)
    i1 = _pt(px, py, r_in, a1)
    i0 = _pt(px, py, r_in, a0)
    large = int((a1 - a0) > 180)
    return (
        f"M {o0[0]:.2f} {o0[1]:.2f} A {r_out} {r_out} 0 {large} 1 {o1[0]:.2f} {o1[1]:.2f} "
        f"L {i1[0]:.2f} {i1[1]:.2f} A {r_in} {r_in} 0 {large} 0 {i0[0]:.2f} {i0[1]:.2f} Z"
    )


def build_svg() -> str:
    d1, d2, rungs = _helix(cx=33.0, y0=24.0, y1=104.0, amp=11.0, turns=1.5)
    rung_elems = "\n".join(
        f'    <path d="M {x0:.2f} {y:.2f} L {x1:.2f} {y:.2f}"/>' for x0, x1, y in rungs
    )
    outer = _annulus(97.0, 92.0, 36.0, 50.0, 150.0, 258.0)
    mid = _annulus(97.0, 92.0, 23.0, 36.0, 150.0, 258.0)
    inner = _annulus(97.0, 92.0, 10.0, 23.0, 150.0, 258.0)
    pores = "\n".join(
        f'    <circle cx="{x:.2f}" cy="{y:.2f}" r="2.9"/>' for x, y in (_pt(97.0, 92.0, 43.0, a) for a in (175, 205, 240))
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!--
  GenoPhe3D 应用图标
  图形含义：左侧 DNA 双螺旋 = 基因型（Genotype）；右侧三层扇形色带 = 鲍鱼
  贝壳生长纹的深浅斑纹颜色（Phenotype，L*a*b* 颜色表型）；两者共同构成
  「基因型 × 表型颜色」的三维分析主题，背景沿用界面品牌青色。
-->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#35B5C4"/>
      <stop offset="0.55" stop-color="#1B8496"/>
      <stop offset="1" stop-color="#0B4753"/>
    </linearGradient>
    <linearGradient id="bandOuter" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#F9E2B2"/>
      <stop offset="1" stop-color="#EFC177"/>
    </linearGradient>
    <linearGradient id="bandMid" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#D08B57"/>
      <stop offset="1" stop-color="#A85F33"/>
    </linearGradient>
    <linearGradient id="bandInner" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#D7F3F8"/>
      <stop offset="1" stop-color="#79CAD9"/>
    </linearGradient>
    <radialGradient id="highlight" cx="0.3" cy="0.22" r="0.9">
      <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.16"/>
      <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- 底板（品牌青色圆角方块） -->
  <rect x="0" y="0" width="128" height="128" rx="29" fill="url(#bg)"/>
  <rect x="0" y="0" width="128" height="128" rx="29" fill="url(#highlight)"/>
  <rect x="0" y="0" width="128" height="128" rx="29" fill="none"
        stroke="#0C3138" stroke-width="2" opacity="0.35"/>

  <!-- 表型：鲍鱼贝壳生长纹扇形色带 -->
  <g stroke="none">
    <path d="{outer}" fill="url(#bandOuter)"/>
    <path d="{mid}" fill="url(#bandMid)"/>
    <path d="{inner}" fill="url(#bandInner)"/>
  </g>
  <g fill="#0B4753" opacity="0.9">
{pores}
  </g>

  <!-- 基因型：DNA 双螺旋 -->
  <g fill="none" stroke="#FFFFFF" stroke-linecap="round" stroke-linejoin="round">
    <g stroke-width="4.6">
      <path d="{d1}"/>
      <path d="{d2}"/>
    </g>
    <g stroke-width="3.8" opacity="0.92">
{rung_elems}
    </g>
  </g>
</svg>
"""


def main() -> None:
    svg = build_svg()
    OUT.write_text(svg, encoding="utf-8")
    print(f"已生成：{OUT}")


if __name__ == "__main__":
    main()
