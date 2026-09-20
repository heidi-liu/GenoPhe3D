#!/usr/bin/env python3
"""检查界面文案的英文词条是否齐全。

用法::

    python tools/check_i18n.py

扫描 ``genophe3d/`` 里所有 ``tr("…")`` / ``en("…")`` 的字面量，列出
``genophe3d/i18n.py`` 里缺少的条目（缺条目时英文界面会显示中文，不报错）。
返回码非 0 表示存在缺条目，可用于交付前检查。
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PACKAGE = REPO / "genophe3d"


def collect_keys() -> dict[str, set[str]]:
    """收集代码里用到的文案 → 用到的文件集合。"""
    keys: dict[str, set[str]] = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if name not in {"tr", "en"} or not node.args:
                continue
            literal = node.args[0]
            if isinstance(literal, ast.Constant) and isinstance(literal.value, str):
                keys.setdefault(literal.value, set()).add(path.relative_to(REPO).as_posix())
    return keys


def load_translations() -> set[str]:
    sys.path.insert(0, str(REPO))
    from genophe3d.i18n import _EN  # noqa: PLC0415

    return set(_EN)


def main() -> int:
    used = collect_keys()
    known = load_translations()
    missing = {key: files for key, files in used.items() if key not in known}
    # 允许「不含中文」的键（例如纯英文短句）不翻译
    real = {
        key: files for key, files in missing.items()
        if any("\u4e00" <= char <= "\u9fff" for char in key)
    }
    if not real:
        print(f"英文词条齐全：{len(used)} 条文案全部有对照。")
        return 0
    print(f"缺少英文词条 {len(real)} 条（英文界面下会直接显示中文）：")
    for key, files in sorted(real.items()):
        where = "、".join(sorted(files))
        print(f"  - {key!r}  ← {where}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
