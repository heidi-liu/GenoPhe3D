# -*- mode: python ; coding: utf-8 -*-
"""Windows 打包配置 → ``dist/GenoPhe3D/GenoPhe3D.exe``。

由 ``packaging/build_windows.py`` 调用（安装包与便携 zip 在它里面继续生成）：

    python -m PyInstaller --noconfirm --clean \\
        --workpath build/pyinstaller --distpath dist packaging/spec/windows.spec

依赖收集与体积裁剪在 ``_common.py``；这里只写 Windows 特有的部分：
``.ico`` 图标、不 strip（strip 会破坏 MSVC 运行库）。产出的是一整个目录
（onedir），Inno Setup 安装包与便携 zip 都基于它。
"""

import sys
from pathlib import Path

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
APP_NAME, APP_VERSION, _APP_ORGANIZATION = app_meta(REPO)

datas, binaries, hiddenimports, excludes = analysis_inputs(REPO, BUILD_DIR)

icon = ASSETS / f"{APP_NAME}.ico"
if not icon.is_file():
    log_message(f"[spec] 警告：没有找到图标 {icon}（先运行 packaging/make_icons.py），本次不带图标")
    icon = None
else:
    log_message(f"[spec] 图标：{icon}")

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
    # 启动阶段的异常不要丢给 bootloader 去弹对话框：窗口模式（console=False）下
    # 弹出的 MessageBox 需要有人点确定，CI 上没人点，进程就一直卡在那里，
    # 验证脚本只能看到一个「超时」，连异常内容都拿不到。
    # 现在由 packaging/launcher.py 自己兜底：异常写进 stderr 并以非零码退出，
    # 需要给用户看的提示由它用 MessageBoxW 弹（CI 与无界面环境下不弹）。
    disable_windowed_traceback=True,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon) if icon else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)
