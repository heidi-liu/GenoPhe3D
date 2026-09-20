"""汇集安装包母本到 ``build/stage/payload``。

内置数据与示例照片的**唯一来源**是仓库里的 ``data/`` 目录——它已经预先整理好
（含抽样后的 GWAS，不再需要原始数百 MB 的 assoc 文件）。本脚本只负责把 ``data/``
原样复制到 PyInstaller 需要的 ``build/stage/payload`` 位置。

原始分析工作目录（``step1_… / step2_… / step3_… / step4_…``）里的超大原始
GWAS、中间结果 ``.npy``、多余模型与输出图**不进仓库，也不再参与打包**。

用法::

    python tools/gather_payload.py [目标目录]   # 默认 build/stage/payload
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"


def gather(target: Path) -> int:
    target = Path(target)
    if not DATA.is_dir():
        print(f"[错误] 找不到内置数据目录：{DATA}", file=sys.stderr)
        print("请先准备 data/（模型权重、色卡、基因型、SHAP 表、示例照片等）。", file=sys.stderr)
        return 1

    target.mkdir(parents=True, exist_ok=True)
    # 先清空旧母本，避免残留文件混进安装包
    for item in target.iterdir():
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        else:
            item.unlink(missing_ok=True)

    shutil.copytree(DATA, target, dirs_exist_ok=True)
    total = sum(f.stat().st_size for f in target.rglob("*") if f.is_file())
    print(f"==> 从 {DATA} 复制安装包母本到 {target}：{total / 1024 / 1024:.1f} MB")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    target = Path(args[0] if args else "build/stage/payload").resolve()
    return gather(target)


if __name__ == "__main__":
    raise SystemExit(main())
