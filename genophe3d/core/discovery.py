"""项目目录结构与内置数据的定位。

路径只有两个来源，界面不再「猜」用户的数据在哪里：

* **内置数据**（模型权重、色卡、参考区域表、参考基因型……）来自
  :mod:`genophe3d.core.datastore`，也就是安装目录下的数据文件夹；
* **用户自己的数据**（照片目录、基因型、表型）只能由用户选择，或者点步骤页的
  「示例数据」按钮填入示例照片目录。

项目文件夹里的四步结果目录由 :func:`workspace_defaults` 决定，结果**直接放在
对应步骤目录下**：``<项目>/step1_image_segmentation/``、
``<项目>/step2_color_calibration/pred_calibrated.tsv`` 等。
"""

from __future__ import annotations

from pathlib import Path

from . import datastore, runtime

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
RESOURCES_DIR = runtime.resources_dir()
PAYLOAD_DIR = RESOURCES_DIR / "payload"


def asset_paths() -> dict[str, Path]:
    """随软件安装的内置数据路径（模型权重、色卡与参考数据）。"""
    return datastore.builtin_paths()


def project_root() -> Path:
    """默认工作目录：源码运行时是仓库根目录，打包运行时是 ``~/GenoPhe3D``。"""
    return runtime.workspace_dir()


#: 工作目录结构：每个步骤一个目录，结果直接放在里面（不再套一层 result_output）
WORKSPACE_STEPS = {
    "step1_output_dir": Path("step1_image_segmentation"),
    "step2_out": Path("step2_color_calibration") / "pred_calibrated.tsv",
    "step3_output": Path("step3_phenotype_prediction"),
    "step4_output": Path("step4_model_interpretation"),
}
#: 上面这些键里，值是「文件」而不是「目录」的（建目录时要取它的父目录）
WORKSPACE_FILES = frozenset({"step2_out"})


def workspace_defaults(root: Path) -> dict[str, Path]:
    """项目文件夹里的默认输出位置。"""
    return {key: root / relative for key, relative in WORKSPACE_STEPS.items()}


def ensure_workspace(root: Path) -> None:
    """创建默认输出目录（失败时静默跳过，由页面提示用户手动选择）。

    ``step2_out`` 指向的是文件（``pred_calibrated.tsv``），这里只建它的父目录；
    早期版本会在文件位置上建出一个同名目录，导致颜色校正报
    ``IsADirectoryError``，所以遇到空的同名目录会顺手清掉。
    """
    for key, relative in WORKSPACE_STEPS.items():
        is_file = key in WORKSPACE_FILES
        target = root / relative
        if is_file:
            target = target.parent
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError:
            continue
    for key in WORKSPACE_FILES:
        file_path = root / WORKSPACE_STEPS[key]
        try:
            if file_path.is_dir() and not any(file_path.iterdir()):
                file_path.rmdir()
        except OSError:
            continue


def autodetect_paths(app_root: Path | None = None) -> dict[str, Path]:
    """可自动补全的路径：内置数据 + 当前项目的四步输出位置。

    用户自己的输入数据（照片目录、基因型、表型）永远不预填，需要演示时点
    步骤页的「示例数据」按钮。
    """
    root = app_root or project_root()
    found: dict[str, Path] = {}
    builtin = datastore.builtin_paths()
    field_of = {
        "step1_model_3parts": "step1_model_3parts",
        "step1_model_pattern": "step1_model_pattern",
        "step2_real": "step2_real",
        "step2_color_card": "step2_color_card",
        "step2_region_reference": "step2_region_data",
        "step3_ref_snp": "step3_ref_snp",
        "step3_ref_phe": "step3_ref_phe",
        "step3_cand_snp": "step3_cand_snp",
        "step3_true_phe": "step3_true",
        "step4_shap_table": "step4_shap_table",
        "step4_gwas": "step4_gwas",
    }
    for key, name in field_of.items():
        path = builtin.get(key)
        if path:
            found[name] = path
    try:
        has_project = root.is_dir() and any(root.iterdir())
    except OSError:
        has_project = False
    if has_project:
        for key, path in workspace_defaults(root).items():
            found.setdefault(key, path)
    return found


def count_images(
    directory: str | Path,
    extensions: tuple[str, ...] = ("jpg", "jpeg", "png", "tif", "tiff", "bmp"),
) -> int:
    """统计目录中常见图片数量（不递归）。"""
    folder = Path(directory).expanduser()
    if not folder.is_dir():
        return 0
    total = 0
    for item in folder.iterdir():
        if item.is_file() and item.suffix.lower().lstrip(".") in extensions:
            total += 1
    return total
