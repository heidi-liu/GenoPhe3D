# -*- mode: python ; coding: utf-8 -*-
"""GenoPhe3D 打包公共部分：依赖收集、体积裁剪、hidden imports。

三个平台的 spec 各自独立，由各自的构建脚本调用：

===================  ============================  ==================================
spec                 产物                          打包脚本
===================  ============================  ==================================
``macos.spec``       ``dist/GenoPhe3D.app``        ``packaging/build_macos.sh``
``windows.spec``     ``dist/GenoPhe3D/*.exe``      ``packaging/build_windows.py``
``linux.spec``       ``dist/GenoPhe3D/GenoPhe3D``  ``packaging/build_linux.sh``
===================  ============================  ==================================

分工原则：**只有三平台完全一致的东西**才写在这里（收哪些包、丢哪些文件、补哪些
hidden import）。任何平台特有的行为（.app 打包、图标、签名、strip）都留在各自的
spec 里，改动一个平台不会顺带影响另外两个。
"""

from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)

# ---------------------------------------------------------------------------
# 体积裁剪：明显用不到的内容直接丢掉
# ---------------------------------------------------------------------------
#: 路径片段命中即丢弃（源路径与打包后的目标路径都按这个规则过滤）
DROP_DIR_PARTS = (
    "/include/",
    "/include_dirs/",
    "/test/",
    "/tests/",
    "/testing/",
    "/matplotlib/mpl-data/sample_data/",
)

#: 这些后缀是源码 / 头文件 / 静态库，运行时用不到
DROP_SUFFIXES = (".a", ".h", ".hpp", ".c", ".cc", ".cu", ".cuh", ".pyx", ".pyi")


def drop_reason(path: str) -> str:
    """返回需要丢弃的原因（不需要丢弃时返回空串）。"""
    text = "/" + str(path).replace("\\", "/")
    for part in DROP_DIR_PARTS:
        if part in text:
            return part
    name = text.rsplit("/", 1)[-1]
    if name.endswith(DROP_SUFFIXES):
        return name.rsplit(".", 1)[-1]
    return ""


def keep(path: str) -> bool:
    return not drop_reason(path)


def filtered(entries):
    """按 :func:`drop_reason` 过滤 PyInstaller 的 ``(源, 目标, 类型)`` 列表。"""
    return [item for item in entries if keep(item[0])]


# ---------------------------------------------------------------------------
# 要收集的依赖
# ---------------------------------------------------------------------------
#: 既收数据文件、又收动态库与子模块的重依赖
DATA_AND_LIB_PACKAGES = (
    "ultralytics",
    "shap",
    "tensorflow",
    "torch",
    "torchvision",
    "sklearn",
)

#: 只需要收数据文件的包（动态库由 PyInstaller 自己的 hook 负责）
DATA_ONLY_PACKAGES = ("cv2", "h5py", "matplotlib", "pandas", "scipy", "numpy", "PIL", "yaml")

#: 静态分析看不到、必须显式补进来的模块（动态导入 / 插件式注册）
EXTRA_HIDDEN_IMPORTS = (
    "genophe3d.pipeline.segmentation_yolo",
    "genophe3d.pipeline.color_calibration",
    "genophe3d.pipeline.mtrn_resnet",
    "genophe3d.pipeline.interpretation_plots",
    "genophe3d.pipeline.prediction_evaluation",
    "genophe3d.core.env_check",
    "genophe3d.core.datastore",
    "genophe3d.ui.pages.home",
    "genophe3d.ui.pages.step1",
    "genophe3d.ui.pages.step2",
    "genophe3d.ui.pages.step3",
    "genophe3d.ui.pages.step4",
    "genophe3d.ui.pages.settings_dialog",
    "genophe3d.ui.data_card",
    "sklearn.utils._typedefs",
    "sklearn.neighbors._partition_nodes",
    "scipy._lib.array_api_compat.numpy.fft",
)

#: 明显用不到的大块头，排除后安装包小很多
#:
#: 注意：**不要**把 ``keras.applications`` 加进来。Keras 2.15 的
#: ``keras/__init__.py`` 里有 ``from keras import applications``，一旦排除这个
#: 子模块，冻结后的程序里 ``import keras`` 会抛
#: ``ImportError: cannot import name 'applications' from partially initialized
#: module 'keras'``，Step 3（表型预测）与 Step 4（模型解释）都会在加载阶段退出。
#: 它体积很小（约 0.9 MB），保留的代价远低于分析步骤跑不起来。
EXCLUDES = (
    "tkinter",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
    "sphinx",
    "tensorflow_datasets",
    "tensorboard",
    # ultralytics 只是可选地用 polars 导出表格，本项目不用（省 ~115 MB）
    "polars",
    # 不要把 pkg_resources 打进冻结程序：PyInstaller 只要收进它就会挂上
    # pyi_rth_pkgres 运行时钩子，该钩子在**程序启动阶段**导入 pkg_resources，
    # 而 setuptools 78–80 的 pkg_resources 会以顶层名字导入 vendored 的
    # jaraco.* / backports.tarfile，静态分析收不全 backports —— 于是
    # 「打包成功、程序一启动就 ModuleNotFoundError: No module named 'backports'」。
    # 依赖清单已把 setuptools 固定到 84（>=81 起不再提供 pkg_resources），
    # 这里再显式排除一次做双保险；本项目与全部分析依赖都不 import 它。
    "pkg_resources",
)


# ---------------------------------------------------------------------------
# 路径与应用信息
# ---------------------------------------------------------------------------
def log_message(message: str) -> None:
    """spec 里的进度信息。

    ``flush=True`` 是必需的：构建脚本把 PyInstaller 的输出重定向到
    ``build/logs/pyinstaller-*.log``，此时 stdout 是块缓冲的，不 flush 的话这些行
    会等到进程结束才落到文件末尾，和 PyInstaller 自己的 INFO 行错开，排查时反而
    看不到「收了多少母本、裁掉多少文件」是在哪一步发生的。
    """
    print(message, flush=True)


def repo_root(spec_dir) -> Path:
    """``<repo>/packaging/spec`` → ``<repo>``。"""
    return Path(spec_dir).resolve().parents[1]


def entry_script(repo: Path) -> Path:
    """PyInstaller 的入口脚本（两种运行角色都由它分派）。"""
    return Path(repo) / "packaging" / "launcher.py"


def app_meta(repo: Path):
    """从 ``genophe3d/branding.py`` 读应用名 / 版本 / 组织名（唯一来源）。"""
    text = str(repo)
    if text not in sys.path:
        sys.path.insert(0, text)
    from genophe3d.branding import APP_NAME, APP_ORGANIZATION, APP_VERSION

    return APP_NAME, APP_VERSION, APP_ORGANIZATION


# ---------------------------------------------------------------------------
# 打包输入
# ---------------------------------------------------------------------------
def analysis_inputs(repo, build_dir=None, log=log_message):
    """返回 ``Analysis()`` 需要的 ``(datas, binaries, hiddenimports, excludes)``。"""
    repo = Path(repo)
    build_dir = Path(build_dir) if build_dir is not None else repo / "build"

    resources = repo / "genophe3d" / "resources"
    if not resources.is_dir():
        raise SystemExit(f"[spec] 找不到程序资源目录：{resources}")
    datas = [(str(resources), "genophe3d/resources")]
    docs = repo / "docs"
    datas.append((str(docs / "index.html"), "docs"))
    for name in ("assets", "css", "docs", "js", "Shots"):
        datas.append((str(docs / name), f"docs/{name}"))


    # 安装包母本：tools/gather_payload.py 汇集到 build/stage/payload。
    # 程序首次运行时把它复制到安装目录下的数据文件夹（genophe3d/core/datastore.py）。
    payload = build_dir / "stage" / "payload"
    if payload.is_dir():
        files = [item for item in payload.rglob("*") if item.is_file()]
        size_mb = sum(item.stat().st_size for item in files) / 1024 / 1024
        datas.append((str(payload), "genophe3d/resources/payload"))
        log(f"[spec] 安装包母本：{payload}（{len(files)} 个文件 / {size_mb:.1f} MB）")
    else:
        log(
            f"[spec] 警告：没有找到 {payload}，打包后的程序将没有内置数据与示例照片。"
            "请先运行 tools/gather_payload.py（构建脚本都会自动跑一遍）"
        )

    binaries = []
    hiddenimports = sorted(collect_submodules("genophe3d"))

    # 重依赖：只收「真正的数据文件 + 动态库 + 子模块」。
    # 不用 collect_all：它会把 .py 源码也复制一份当数据文件，白白多出上百 MB。
    for package in DATA_AND_LIB_PACKAGES:
        try:
            datas += filtered(collect_data_files(package))
            binaries += filtered(collect_dynamic_libs(package))
            hiddenimports += collect_submodules(package)
        except Exception as exc:  # noqa: BLE001 - 缺少某个可选包时继续打包
            log(f"[spec] 跳过 {package}: {exc}")

    for package in DATA_ONLY_PACKAGES:
        try:
            datas += filtered(collect_data_files(package))
        except Exception as exc:  # noqa: BLE001
            log(f"[spec] {package} 数据收集失败：{exc}")

    hiddenimports += list(EXTRA_HIDDEN_IMPORTS)
    return datas, binaries, hiddenimports, list(EXCLUDES)


def trim(analysis, log=log_message):
    """收集后再过滤一次：PyInstaller 的 hook 可能又把丢掉的文件加回来。"""
    before = len(analysis.binaries) + len(analysis.datas)
    analysis.binaries = filtered(analysis.binaries)
    analysis.datas = filtered(analysis.datas)
    after = len(analysis.binaries) + len(analysis.datas)
    log(f"[spec] 体积裁剪：{before - after} 个文件被排除，剩余 {after} 个")
    return analysis
