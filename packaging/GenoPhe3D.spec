# -*- mode: python ; coding: utf-8 -*-
"""GenoPhe3D 的 PyInstaller 打包配置（macOS / Windows / Linux 通用）。

生成物：

* macOS  : ``dist/GenoPhe3D.app``（再由 build_macos.sh 打成 .dmg）
* Windows: ``dist/GenoPhe3D/GenoPhe3D.exe``（再由 Inno Setup 打成安装包）
* Linux  : ``dist/GenoPhe3D/GenoPhe3D``

打包内容分两部分：

1. 程序代码与图标（``genophe3d/``）；
2. **安装包母本** ``build/stage/payload`` → ``genophe3d/resources/payload``：
   模型权重、色卡、参考数据与示例照片。程序第一次运行时把母本复制到安装目录
   下的数据文件夹（见 ``genophe3d/core/datastore.py``），之后界面只用那一份，
   用户可以修改，卸载时连数据目录一起删除即可。

体积控制（详见 :func:`_drop_reason`）：

* 不再用 ``collect_all``（它把 ``.py`` 也当数据文件复制一份，白白多出上百 MB）；
* 丢掉 TensorFlow 头文件、各种 test 目录与 matplotlib 示例数据。

注意：**不能**丢掉 ``libtensorflow_cc``——macOS 的
``tensorflow/python/_pywrap_tensorflow_internal.so`` 直接链接它，缺了会
``Library not loaded`` 而让 Step 3/4 起不来。它体积很大（约 560 MB），
构建脚本会在打包后用 ``strip -x`` 去掉本地符号（能省约 270 MB）。
同样**不能**丢掉 ``tensorflow/lite``：TensorFlow 2.15 的
``import tensorflow`` 会连带导入 tflite 的 metrics 扩展模块。
"""

import importlib.util
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)

SPEC_DIR = Path(SPECPATH).resolve()
REPO = SPEC_DIR.parent
BUILD_DIR = REPO / "build"
ASSETS_DIR = BUILD_DIR / "assets"

sys.path.insert(0, str(REPO))
from genophe3d.branding import APP_NAME, APP_ORGANIZATION, APP_VERSION  # noqa: E402

block_cipher = None


# ---------------------------------------------------------------------------
# 体积控制：明显用不到的内容直接丢掉
# ---------------------------------------------------------------------------
#: 路径片段命中即丢弃（源路径与打包后的目标路径都按这个规则过滤）
_DROP_DIR_PARTS = (
    "/include/",
    "/include_dirs/",
    "/test/",
    "/tests/",
    "/testing/",
    "/matplotlib/mpl-data/sample_data/",
)
#: 文件名以这些前缀开头即丢弃
_DROP_NAME_PREFIXES = ()
#: 这些后缀是源码 / 头文件 / 静态库，运行时用不到
_DROP_SUFFIXES = (".a", ".h", ".hpp", ".c", ".cc", ".cu", ".cuh", ".pyx", ".pyi")


def _drop_reason(path: str) -> str:
    """返回需要丢弃的原因（不需要丢弃时返回空串）。"""
    text = "/" + str(path).replace("\\", "/")
    for part in _DROP_DIR_PARTS:
        if part in text:
            return part
    name = text.rsplit("/", 1)[-1]
    for prefix in _DROP_NAME_PREFIXES:
        if name.startswith(prefix):
            return prefix
    if name.endswith(_DROP_SUFFIXES):
        return name.rsplit(".", 1)[-1]
    return ""


def _keep(path: str) -> bool:
    return not _drop_reason(path)


def _filter(entries):
    return [item for item in entries if _keep(item[0])]


# ---------------------------------------------------------------------------
# 资源
# ---------------------------------------------------------------------------
datas = [(str(REPO / "genophe3d" / "resources"), "genophe3d/resources")]

# 安装包母本（tools/gather_payload.py 汇集到 build/stage/payload）
payload = BUILD_DIR / "stage" / "payload"
payload_size = 0
if payload.is_dir():
    datas.append((str(payload), "genophe3d/resources/payload"))
    payload_size = sum(item.stat().st_size for item in payload.rglob("*") if item.is_file())
    print(f"[spec] 安装包母本：{payload}（{payload_size / 1024 / 1024:.1f} MB）")
else:
    print(
        f"[spec] 警告：没有找到 {payload}，打包后的程序将没有内置数据与示例数据。"
        "请先运行 tools/gather_payload.py"
    )

binaries = []
hiddenimports = sorted(collect_submodules("genophe3d"))

# 重依赖：只把「真正的数据文件 + 动态库 + 子模块」收进来。
# 不再用 collect_all：它会把 .py 源码也复制成数据文件，多出上百 MB。
for package in ("ultralytics", "shap", "tensorflow", "torch", "torchvision", "sklearn"):
    try:
        datas += _filter(collect_data_files(package))
        binaries += _filter(collect_dynamic_libs(package))
        hiddenimports += collect_submodules(package)
    except Exception as exc:  # noqa: BLE001 - 缺少某个可选包时继续打包
        print(f"[spec] 跳过 {package}: {exc}")

for package in ("cv2", "h5py", "matplotlib", "pandas", "scipy", "numpy", "PIL", "yaml"):
    try:
        datas += _filter(collect_data_files(package))
    except Exception as exc:  # noqa: BLE001
        print(f"[spec] {package} 数据收集失败：{exc}")

hiddenimports += [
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
]

# setuptools 的 pkg_resources 只要出现在构建环境里，就会被 PyInstaller 的
# ``pyi_rth_pkgres`` 运行时钩子在启动阶段导入。setuptools 78–80 的 pkg_resources
# 会以**顶层名字**去导入 vendored 的 ``jaraco.*`` 与 ``backports.tarfile``，
# 而 PyInstaller 的静态分析收不全 backports —— 冻结后的程序一启动就
# ``ModuleNotFoundError: No module named 'backports'``（CI 的 Linux 构建 2026-09-20
# 就是这样失败的：能打包出文件，但跑不起来）。这里按需显式收进来；
# 构建环境若用不含 pkg_resources 的新版 setuptools（>=81），这两个都不会被加进去。
for optional in ("backports", "backports.tarfile"):
    try:
        if importlib.util.find_spec(optional) is not None:
            hiddenimports.append(optional)
            print(f"[spec] 补充 pkg_resources 的动态依赖：{optional}")
    except (ImportError, ValueError):  # 父包缺失等异常情况：跳过即可
        continue

# 明显用不到的大块头，排除后安装包小很多
#
# 注意：不要把 ``keras.applications`` 加进来。Keras 2.15 的 ``keras/__init__.py``
# 里就有 ``from keras import applications``，一旦把这个子模块排除，冻结后的程序
# 里 ``import keras`` 会直接抛
# ``ImportError: cannot import name 'applications' from partially initialized
# module 'keras'``，Step 3（表型预测）与 Step 4（模型解释）会因为
# ``from tensorflow.keras import layers`` 失败而无法启动。
# 该子模块体积很小（约 0.9 MB），保留它的代价远低于分析步骤无法运行。
excludes = [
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
]

if sys.platform == "darwin":
    icon = str(ASSETS_DIR / "GenoPhe3D.icns")
else:
    icon = str(ASSETS_DIR / "GenoPhe3D.ico")
if not Path(icon).exists():
    icon = None

info_plist = {
    "CFBundleName": APP_NAME,
    "CFBundleDisplayName": APP_NAME,
    "CFBundleIdentifier": "com.genophe3d.desktop",
    "CFBundleShortVersionString": APP_VERSION,
    "CFBundleVersion": APP_VERSION,
    "CFBundleExecutable": APP_NAME,
    "NSHumanReadableCopyright": f"{APP_ORGANIZATION} · MTRN-iPP",
    "NSHighResolutionCapable": True,
    "LSMinimumSystemVersion": "11.0",
    "LSApplicationCategoryType": "public.app-category.education",
    "NSRequiresAquaSystemAppearance": False,
}

a = Analysis(
    [str(SPEC_DIR / "launcher.py")],
    pathex=[str(REPO)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# 收集阶段已经过滤过一遍，这里再按目标路径过滤一次：PyInstaller 的 hook
# （例如 tensorflow 自己的 hook）可能又把前面丢掉的文件加回来。
_before = len(a.binaries) + len(a.datas)
a.binaries = _filter(a.binaries)
a.datas = _filter(a.datas)
_after = len(a.binaries) + len(a.datas)
print(f"[spec] 体积裁剪：{_before - _after} 个文件被排除，剩余 {_after} 个")

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=sys.platform != "win32",
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=str(SPEC_DIR / "entitlements.plist") if sys.platform == "darwin" else None,
    icon=icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=sys.platform != "win32",
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=icon,
        bundle_identifier="com.genophe3d.desktop",
        info_plist=info_plist,
    )
