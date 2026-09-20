# -*- mode: python ; coding: utf-8 -*-
"""Linux 打包配置 → ``dist/GenoPhe3D/GenoPhe3D``（tar.gz 由 build_linux.sh 生成）。

由 ``packaging/build_linux.sh`` 调用：

    python -m PyInstaller --noconfirm --clean \\
        --workpath build/pyinstaller --distpath dist packaging/spec/linux.spec

依赖收集与体积裁剪在 ``_common.py``；这里只写 Linux 特有的部分：
没有 .app / BUNDLE，EXE 的 icon 参数在 Linux 上不起作用（桌面图标由
``build_linux.sh`` 拷进产物目录的 ``GenoPhe3D.png`` 负责），所以留空。
"""

import sys
from pathlib import Path

SPEC_DIR = Path(SPECPATH).resolve()
sys.path.insert(0, str(SPEC_DIR))

from _common import analysis_inputs, app_meta, entry_script, repo_root, trim  # noqa: E402

REPO = repo_root(SPEC_DIR)
BUILD_DIR = REPO / "build"
APP_NAME, APP_VERSION, _APP_ORGANIZATION = app_meta(REPO)

datas, binaries, hiddenimports, excludes = analysis_inputs(REPO, BUILD_DIR)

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
    entitlements_file=None,
    icon=None,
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
