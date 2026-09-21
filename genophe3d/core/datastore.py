"""内置数据与示例数据：随安装创建在安装目录下的可写数据文件夹。

设计要点
--------

1. **安装包里只有一份只读母本**（``genophe3d/resources/payload``，源码运行时是
   构建产生的 ``build/stage/payload``）。安装包自身不直接参与分析。
2. **首次运行（或安装脚本调用 ``GenoPhe3D --install-data``）时**，把母本复制到
   *数据根目录*，之后界面一律使用这一份：都是普通文件，用户可以直接修改
   （例如替换色卡、换模型权重），也可以整个删掉。
3. **数据根目录默认就在安装目录里**，所以「删除安装目录 = 完全卸载」：

   ==========  ==========================================================
   macOS       ``<GenoPhe3D.app 所在目录>/GenoPhe3D-Data``
   Windows     ``<安装目录>\\GenoPhe3D-Data``
   Linux       ``<安装目录>/GenoPhe3D-Data``
   ==========  ==========================================================

   安装目录不可写时（例如装进 ``/Applications`` 或 ``Program Files`` 且没有
   权限），自动回退到系统用户数据目录，界面里会显示实际位置。

4. 数据根目录结构（``builtin`` 是内置数据，``demo`` 只有示例照片）::

       <数据根目录>/
         builtin/
           models/{threeparts_best.pt, patterns_best.pt}
           color_calibration/{color_card.txt, real_sorted.txt, region_data_reference.csv}
           step3/{train_genotype_transposed_top2000.txt, new_train_lab_phe.txt,
                  test_genotype_transposed_top2000.txt, test_lab_phe.txt}
           step3/models/MTRN_model_1.h5
           step4/{shap_snp_importance_b_sorted.tsv, gwas.assoc.txt}
         demo/step1_images/*.png
         README.txt
         .installed.json

   可用环境变量 ``GENOPHE3D_DATA_HOME`` 指定别的位置（便携 / 测试场景）。
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from ..branding import APP_NAME, APP_VERSION
from . import runtime

#: 安装进度回调：--install-data 用它逐项打印进度（界面首次运行时不传）
ProgressFn = Callable[[str], None]

#: 数据根目录名（安装目录下的文件夹名）
DATA_FOLDER_NAME = f"{APP_NAME}-Data"
#: 安装标记与说明文件名
MARKER_NAME = ".installed.json"
README_NAME = "README.txt"
#: 数据布局版本：改动目录结构时 +1，老数据目录会自动补齐缺失文件
LAYOUT_VERSION = 2

# ---------------------------------------------------------------------------
# 数据根目录里的相对路径
# ---------------------------------------------------------------------------
#: 内置数据（可修改）：键名与界面字段一一对应
BUILTIN_FILES: dict[str, str] = {
    "step1_model_3parts": "models/threeparts_best.pt",
    "step1_model_pattern": "models/patterns_best.pt",
    "step2_color_card": "color_calibration/color_card.txt",
    "step2_real": "color_calibration/real_sorted.txt",
    "step2_region_reference": "color_calibration/region_data_reference.csv",
    "step3_ref_snp": "step3/train_genotype_transposed_top2000.txt",
    "step3_ref_phe": "step3/new_train_lab_phe.txt",
    "step3_cand_snp": "step3/test_genotype_transposed_top2000.txt",
    "step3_true_phe": "step3/test_lab_phe.txt",
    "step3_models_dir": "step3/models",
    "step4_shap_table": "step4/shap_snp_importance_b_sorted.tsv",
    "step4_gwas": "step4/gwas.assoc.txt",
}
#: 内置数据里需要保留的目录（母本目录为空时不创建）
BUILTIN_DIR_KEYS = ("step3_models_dir",)
#: 示例数据（只有第一步的输入照片）
DEMO_DIRS: dict[str, str] = {"step1_images": "step1_images"}

#: 兜底目录（安装目录不可写时使用）
FALLBACK_SUBDIR = "Data"


# ---------------------------------------------------------------------------
# 目录
# ---------------------------------------------------------------------------
def install_dir() -> Path:
    """软件安装目录。

    macOS 是 ``GenoPhe3D.app`` 本身，Windows / Linux 是可执行文件所在目录。
    源码运行时返回仓库根目录。
    """
    if not runtime.is_frozen():
        return runtime.bundle_dir()
    executable = Path(sys.executable).resolve()
    if sys.platform == "darwin" and executable.parent.name == "MacOS":
        return executable.parents[2]  # .../GenoPhe3D.app
    return executable.parent


def default_data_root() -> Path:
    """安装目录里的数据根目录。"""
    base = install_dir()
    if sys.platform == "darwin" and base.suffix == ".app":
        # .app 包经过签名，往里写会破坏签名，因此与 .app 并排存放
        return base.parent / DATA_FOLDER_NAME
    return base / DATA_FOLDER_NAME


def fallback_data_root() -> Path:
    """安装目录不可写时的回退位置（系统用户数据目录）。"""
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / APP_NAME / FALLBACK_SUBDIR
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        return Path(base) / APP_NAME / FALLBACK_SUBDIR
    base = os.environ.get("XDG_DATA_HOME") or str(home / ".local" / "share")
    return Path(base) / APP_NAME / FALLBACK_SUBDIR.lower()


def data_root() -> Path:
    """数据根目录（内置数据 + 示例数据）。"""
    override = os.environ.get("GENOPHE3D_DATA_HOME")
    if override:
        return Path(override).expanduser()
    if not runtime.is_frozen():
        # 源码运行时放在仓库下的隐藏目录，卸载软件时不会遗留用户数据
        return runtime.workspace_dir() / ".genophe3d" / "data"
    default = default_data_root()
    if default.exists() or _is_writable(default.parent):
        return default
    return fallback_data_root()


def builtin_dir() -> Path:
    """内置数据目录（可修改）。"""
    return data_root() / "builtin"


def demo_dir() -> Path:
    """示例数据目录。"""
    return data_root() / "demo"


def demo_images_dir() -> Path:
    """示例照片目录（示例数据按钮唯一会填入的路径）。"""
    return demo_dir() / DEMO_DIRS["step1_images"]


# ---------------------------------------------------------------------------
# 母本（安装包内的只读副本）
# ---------------------------------------------------------------------------
def payload_dir() -> Path:
    """安装包里的母本目录。"""
    override = os.environ.get("GENOPHE3D_PAYLOAD")
    if override:
        return Path(override).expanduser()
    if runtime.is_frozen():
        return runtime.resources_dir() / "payload"
    # 源码运行：优先用 tools/gather_payload.py 汇集出来的母本
    staged = runtime.bundle_dir() / "build" / "stage" / "payload"
    if staged.is_dir():
        return staged
    return runtime.resources_dir() / "payload"


def payload_builtin_dir() -> Path:
    return payload_dir() / "builtin"


def payload_demo_dir() -> Path:
    return payload_dir() / "demo"


def _legacy_sources() -> dict[str, Path]:
    """仓库内整理好的内置数据源（``data/builtin``，结构与 :data:`BUILTIN_FILES` 一致）。

    原始分析目录 ``step1_… / step4_…`` 不再进仓库，内置数据统一收敛到 ``data/``，
    其相对路径与打包后的数据目录完全一致，源码运行时从这里直接取用。
    """
    base = runtime.workspace_dir() / "data" / "builtin"
    return {key: base / relative for key, relative in BUILTIN_FILES.items()}


def demo_master_images() -> Path:
    """示例照片母本目录。"""
    staged = payload_demo_dir() / DEMO_DIRS["step1_images"]
    if staged.is_dir() and any(staged.glob("*.png")):
        return staged
    return runtime.workspace_dir() / "data" / "demo" / "step1_images"


def master_sources() -> dict[str, Path]:
    """内置数据的母本路径（键名同 :data:`BUILTIN_FILES`）。"""
    staged = payload_builtin_dir()
    legacy = _legacy_sources()
    resolved: dict[str, Path] = {}
    for key, relative in BUILTIN_FILES.items():
        candidate = staged / relative
        if candidate.exists():
            resolved[key] = candidate
        elif legacy.get(key) and Path(legacy[key]).exists():
            resolved[key] = Path(legacy[key])
        else:
            resolved[key] = candidate
    return resolved


# ---------------------------------------------------------------------------
# 安装（复制母本到数据根目录）
# ---------------------------------------------------------------------------
@dataclass
class DataReport:
    """一次「安装内置数据」的结果。"""

    root: Path
    created: list[Path] = field(default_factory=list)
    skipped: bool = False
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        if self.errors:
            return "；".join(self.errors[:3])
        if self.skipped:
            return "内置数据已就绪"
        return f"新安装 {len(self.created)} 个文件"


def _is_writable(folder: Path) -> bool:
    """目录是否（可创建并）可写。"""
    probe = folder / f".{APP_NAME.lower()}-writable"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _copy_file(source: Path, target: Path) -> None:
    """复制单个文件；先写临时文件再改名，避免中断后留下半个文件。"""
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".part")
    try:
        shutil.copy2(source, temp)
        os.replace(temp, target)
    finally:
        if temp.exists():
            try:
                temp.unlink()
            except OSError:
                pass


def _copy_tree_files(source: Path, target_dir: Path) -> list[Path]:
    """把一个母本目录里的文件复制到目标目录（不覆盖已有文件）。"""
    created: list[Path] = []
    if not source.is_dir():
        return created
    for item in sorted(source.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(source)
        target = target_dir / rel
        if target.exists():
            continue
        _copy_file(item, target)
        created.append(target)
    return created


def _marker_path() -> Path:
    return data_root() / MARKER_NAME


def _read_marker() -> dict:
    try:
        return json.loads(_marker_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _write_marker(created: int) -> None:
    payload = {
        "app": APP_NAME,
        "version": APP_VERSION,
        "layout": LAYOUT_VERSION,
        "installed_at": datetime.now().isoformat(timespec="seconds"),
        "files": created,
    }
    try:
        _marker_path().write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def _write_readme(root: Path) -> None:
    text = f"""\
{APP_NAME} 数据目录
===================

本文件夹由 {APP_NAME} 在安装（首次运行）时创建，与软件安装目录放在一起，
删除软件时一并删除即可完成卸载。

builtin/   内置数据：模型权重、色卡、足底实测 Lab、参考区域表、示例基因型与
           表型、已训练模型、SHAP 表与 GWAS 结果。
           都是普通文件，可以**直接修改**（例如换成自己的色卡或权重）。
           改坏了可以在软件里「设置与环境检测 → 内置数据 → 恢复内置数据」还原。

demo/      示例数据：只有第一步的示例照片目录（demo/step1_images）。
           分析结果不会写在这里，而是写在所选项目的文件夹里。

注意：软件升级或卸载时不会自动删除本文件夹里的内容；确认不再需要时手动删除。
"""
    try:
        target = root / README_NAME
        if not target.exists():
            target.write_text(text, encoding="utf-8")
    except OSError:
        pass


def ensure_data(force: bool = False, progress: ProgressFn | None = None) -> DataReport:
    """确认数据根目录里已经有全部内置数据与示例数据。

    ``force=True`` 会从母本覆盖（用于「恢复内置数据」）；默认只补齐缺失的文件，
    已经存在的文件（用户可能改过）保持原样。

    ``progress`` 收到的是逐项进度文本（安装了哪一项、母本在哪）。``--install-data``
    把它打印出来，于是「卡住」这件事在日志里有明确的位置，而不是只有一个超时。
    """
    root = data_root()
    report = DataReport(root=root)

    def tell(message: str) -> None:
        if progress is not None:
            progress(message)

    marker = _read_marker()
    if not force and marker.get("layout") == LAYOUT_VERSION:
        tell(f"内置数据已就绪，跳过复制：{root}")
        return DataReport(root=root, skipped=True)

    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        report.errors.append(f"无法创建数据目录 {root}：{exc}")
        return report

    sources = master_sources()
    tell(f"数据目录：{root}")
    tell(f"母本目录：{payload_dir()}")
    for key, relative in BUILTIN_FILES.items():
        source = sources.get(key)
        target = root / "builtin" / relative
        if source is None:
            report.errors.append(f"缺少内置数据 {relative}")
            continue
        if source.is_dir():
            if not source.exists():
                continue  # 目录型内置数据可以不存在（界面会提示）
            tell(f"安装目录：builtin/{relative}")
            try:
                if force:
                    target.mkdir(parents=True, exist_ok=True)
                    for item in sorted(source.rglob("*")):
                        if item.is_file():
                            _copy_file(item, target / item.relative_to(source))
                            report.created.append(target / item.relative_to(source))
                else:
                    report.created.extend(_copy_tree_files(source, target))
            except OSError as exc:
                report.errors.append(f"{relative}：{exc}")
            continue
        if not source.is_file():
            report.errors.append(f"缺少内置数据 {relative}")
            continue
        if target.is_file() and not force:
            tell(f"已存在，跳过：builtin/{relative}")
            continue
        # 母本里的两个 YOLO 权重各 50 MB 上下，逐项打印才不会「一卡就是半小时」
        tell(f"复制：builtin/{relative}（{source.stat().st_size / 1024 / 1024:.1f} MB）")
        try:
            _copy_file(source, target)
            report.created.append(target)
        except OSError as exc:
            report.errors.append(f"{relative}：{exc}")

    demo_source = demo_master_images()
    tell(f"示例照片母本：{demo_source}")
    try:
        if demo_source.is_dir():
            target = demo_images_dir()
            if force and target.exists():
                shutil.rmtree(target, ignore_errors=True)
            report.created.extend(_copy_tree_files(demo_source, target))
        else:
            report.errors.append("缺少示例照片")
    except OSError as exc:
        report.errors.append(f"示例照片：{exc}")

    _write_readme(root)
    if report.ok:
        _write_marker(len(report.created))
    tell(f"完成：新安装 {len(report.created)} 个文件")
    return report


def restore_data(progress: ProgressFn | None = None) -> DataReport:
    """从母本覆盖恢复内置数据与示例数据（用户改动会被覆盖）。"""
    return ensure_data(force=True, progress=progress)


def remove_data() -> tuple[bool, str]:
    """删除整个数据目录；返回 ``(是否成功, 说明)``。"""
    root = data_root()
    if not root.exists():
        return True, "数据目录不存在"
    try:
        shutil.rmtree(root)
        return True, str(root)
    except OSError as exc:
        return False, f"{root}：{exc}"


def data_size() -> int:
    """数据目录占用空间（字节）。"""
    root = data_root()
    if not root.exists():
        return 0
    total = 0
    for item in root.rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


# ---------------------------------------------------------------------------
# 查询
# ---------------------------------------------------------------------------
def builtin_path(key: str) -> Path:
    """内置数据文件在数据根目录里的位置（不保证存在）。"""
    relative = BUILTIN_FILES.get(key)
    return builtin_dir() / relative if relative else builtin_dir()


def builtin_paths() -> dict[str, Path]:
    """全部内置数据路径（用于自动填写界面）。"""
    return {key: builtin_path(key) for key in BUILTIN_FILES}


def is_builtin(path: str | Path) -> bool:
    """路径是否位于数据目录（内置数据 / 示例数据）内。"""
    if not path:
        return False
    try:
        resolved = Path(path).expanduser().resolve()
    except (OSError, ValueError):
        return False
    for root in (data_root(), payload_dir()):
        try:
            if resolved.is_relative_to(root.resolve()):
                return True
        except (OSError, ValueError):
            continue
    return False


def installed_keys() -> list[str]:
    """当前确实存在的内置数据键名。"""
    return [key for key, path in builtin_paths().items() if path.exists()]
