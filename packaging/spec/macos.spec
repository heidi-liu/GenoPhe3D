# -*- mode: python ; coding: utf-8 -*-
"""macOS 打包配置 → ``dist/GenoPhe3D.app``（.dmg 由 build_macos.sh 生成）。

由 ``packaging/build_macos.sh`` 调用，不要手工换用别的 spec：

    python -m PyInstaller --noconfirm --clean \\
        --workpath build/pyinstaller --distpath dist packaging/spec/macos.spec

依赖收集与体积裁剪在 ``_common.py``；这里只写 macOS 特有的部分：
``.icns`` 图标、``Info.plist``、entitlements 与 ``BUNDLE``。

注意：**不能**丢掉 ``libtensorflow_cc``——macOS 的
``tensorflow/python/_pywrap_tensorflow_internal.so`` 直接链接它，缺了会
``Library not loaded`` 而让 Step 3/4 起不来。它体积很大（约 560 MB），
``build_macos.sh`` 在打包后用 ``strip -x`` 去掉本地符号（能省约 270 MB）。
同样**不能**丢掉 ``tensorflow/lite``：TensorFlow 2.15 的 ``import tensorflow``
会连带导入 tflite 的 metrics 扩展模块。
"""

import sys
from pathlib import Path

# spec 之间共享 _common.py：PyInstaller 执行 spec 时只保证有 SPECPATH，
# 不会自动把 spec 所在目录加进 sys.path，所以这里显式加一次。
SPEC_DIR = Path(SPECPATH).resolve()
sys.path.insert(0, str(SPEC_DIR))

from _common import (  # noqa: E402
    analysis_inputs,
    app_meta,
    entry_script,
    log_message,
    repo_root,
    trim,
)

REPO = repo_root(SPEC_DIR)
BUILD_DIR = REPO / "build"
ASSETS = BUILD_DIR / "assets"
APP_NAME, APP_VERSION, APP_ORGANIZATION = app_meta(REPO)

datas, binaries, hiddenimports, excludes = analysis_inputs(REPO, BUILD_DIR)

icon = ASSETS / f"{APP_NAME}.icns"
if not icon.is_file():
    log_message(f"[spec] 警告：没有找到图标 {icon}（先运行 packaging/make_icons.py），本次不带图标")
    icon = None
else:
    log_message(f"[spec] 图标：{icon}")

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
    [str(entry_script(REPO))],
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
    noarchive=False,
)
trim(a)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=str(SPEC_DIR.parent / "entitlements.plist"),
    icon=str(icon) if icon else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=True,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

app = BUNDLE(
    coll,
    name=f"{APP_NAME}.app",
    icon=str(icon) if icon else None,
    bundle_identifier="com.genophe3d.desktop",
    info_plist=info_plist,
)
