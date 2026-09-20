#!/usr/bin/env python3
"""构建 Windows 版 GenoPhe3D：绿色版目录 + 便携 zip + Inno Setup 安装包。

用法::

    python packaging\\build_windows.py                     # 完整构建（含安装包）
    python packaging\\build_windows.py --skip-installer     # 只做绿色版目录 + 便携 zip
    python packaging\\build_windows.py --require-installer  # 找不到 Inno Setup 就报错
    python packaging\\build_windows.py --python C:\\Python310\\python.exe
    python packaging\\build_windows.py --dry-run             # 只检查环境、打印计划

产物::

    dist/GenoPhe3D/GenoPhe3D.exe                   绿色版目录
    dist/GenoPhe3D-<版本>-win64-setup.exe          Inno Setup 安装包
    dist/GenoPhe3D-<版本>-win64-portable.zip       便携压缩包

为什么用 Python 而不是批处理
----------------------------
``cmd.exe`` 对换行符（CRLF / LF）、``for /f``、延迟展开与代码页都很敏感，
一旦解析出岔子，可能出现「脚本没有真正执行、但进程仍然返回 0」的情况：
CI 一路绿灯走到 upload-artifact，才发现 ``dist`` 里什么都没有。构建逻辑写成
Python 之后，每一步都显式检查退出码与产物，失败立刻带着原因中断；
批处理 ``build_windows.bat`` 只保留一层薄封装，负责把参数转交到这里。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import NoReturn, Sequence

REPO = Path(__file__).resolve().parents[1]
APP_NAME = "GenoPhe3D"
BUILD_DIR = REPO / "build"
LOG_DIR = BUILD_DIR / "logs"
DIST_DIR = REPO / "dist"
PAYLOAD_DIR = BUILD_DIR / "stage" / "payload"

#: 安装包母本体积下限（两个 YOLO 权重就有 106 MB）：低于它说明 data/ 不完整
PAYLOAD_MIN_MB = 50.0
#: 示例照片张数下限
DEMO_IMAGE_MIN = 20


# ---------------------------------------------------------------------------
# 日志与外部命令
# ---------------------------------------------------------------------------
def note(message: str) -> None:
    print(f"==> {message}", flush=True)


def warn(message: str) -> None:
    print(f"[警告] {message}", flush=True)


def fail(message: str) -> NoReturn:
    """构建失败：抛出 SystemExit，让 CI 在这一步就红掉并打印原因。"""
    raise SystemExit(f"[错误] {message}")


def harden_streams() -> None:
    """日志里的字符无法用当前代码页表示时，替换掉而不是让脚本崩掉。

    不强制改成 UTF-8：本地 Windows 控制台（GBK）能继续正常显示中文，
    而 CI 里统一用 UTF-8（工作流的 ``PYTHONIOENCODING``）写日志。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError, OSError):  # pragma: no cover
            pass


def run(
    command: Sequence[object],
    *,
    log: Path | None = None,
    capture: bool = False,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> list[str]:
    """运行外部命令：实时回显（可选写日志），返回输出行。

    ``check=False`` 时忽略退出码（例如只想知道 ISCC 的版本号）。
    """
    printable = " ".join(str(item) for item in command)
    if not capture:
        print(f"    $ {printable}", flush=True)

    child_env = os.environ.copy()
    child_env.setdefault("PYTHONIOENCODING", "utf-8")
    child_env.setdefault("PYTHONUNBUFFERED", "1")
    if env:
        child_env.update({key: str(value) for key, value in env.items()})

    handle = None
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        handle = log.open("a", encoding="utf-8", errors="replace", buffering=1)
        handle.write(f"\n$ {printable}\n")

    lines: list[str] = []
    try:
        process = subprocess.Popen(
            [str(item) for item in command],
            cwd=str(REPO),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=child_env,
        )
        assert process.stdout is not None  # noqa: S101 - Popen 已指定 PIPE
        for raw in process.stdout:
            line = raw.rstrip("\n")
            lines.append(line)
            if handle is not None:
                handle.write(line + "\n")
            if not capture:
                print(f"    {line}", flush=True)
        code = process.wait()
    except FileNotFoundError as exc:
        fail(f"命令不存在：{command[0]}（{exc}）")
    finally:
        if handle is not None:
            handle.close()

    if code != 0 and check:
        for line in lines[-25:]:
            print(f"    | {line}")
        fail(f"命令失败（退出码 {code}）：{printable}")
    return lines


def env_flag(name: str) -> bool:
    return str(os.environ.get(name, "")).strip().lower() in {"1", "true", "yes", "on"}


# ---------------------------------------------------------------------------
# 构建步骤
# ---------------------------------------------------------------------------
def resolve_python(candidate: str | None) -> str:
    """挑选构建用解释器：``--python`` > ``GENOPHE3D_PYTHON`` > 当前解释器。"""
    options = [candidate, os.environ.get("GENOPHE3D_PYTHON"), sys.executable]
    for option in options:
        if not option:
            continue
        path = Path(option)
        if path.is_file():
            return str(path)
        found = shutil.which(str(option))
        if found:
            return found
        warn(f"解释器不可用，忽略：{option}")
    fail("没有找到可用的 Python 解释器（可以用 --python 指定）")


def check_build_deps(python: str) -> None:
    note(f"检查构建环境：{python}")
    lines = run(
        [
            python,
            "-c",
            "import sys, PySide6, PyInstaller;"
            "print(f'Python {sys.version.split()[0]} | PyInstaller {PyInstaller.__version__}')",
        ],
        capture=True,
    )
    print(f"    {lines[-1] if lines else ''}")


def app_version(python: str) -> str:
    lines = run(
        [
            python,
            "-c",
            "import sys; sys.path.insert(0, '.');"
            "from genophe3d.branding import APP_VERSION; print(APP_VERSION)",
        ],
        capture=True,
    )
    version = lines[-1].strip() if lines else ""
    if not version:
        fail("无法从 genophe3d/branding.py 读取版本号")
    return version


def build_icons(python: str) -> Path:
    note("生成应用图标")
    run([python, "packaging/make_icons.py"])
    icon = BUILD_DIR / "assets" / f"{APP_NAME}.ico"
    if not icon.is_file():
        fail(f"图标没有生成：{icon.relative_to(REPO)}")
    return icon


def gather_payload(python: str) -> None:
    """把内置数据与示例照片汇集到 build/stage/payload，并核对完整性。"""
    note("汇集安装包母本（内置数据 + 示例照片）")
    run([python, "tools/gather_payload.py", str(PAYLOAD_DIR.relative_to(REPO))])

    files = [item for item in PAYLOAD_DIR.rglob("*") if item.is_file()]
    size_mb = sum(item.stat().st_size for item in files) / 1024 / 1024
    images = sum(1 for item in files if item.suffix.lower() in {".png", ".jpg", ".jpeg"})
    print(f"    母本 {len(files)} 个文件 / {size_mb:.1f} MB（示例照片 {images} 张）")
    if not files or size_mb < PAYLOAD_MIN_MB:
        fail(
            f"安装包母本不完整（{size_mb:.1f} MB < {PAYLOAD_MIN_MB:.0f} MB）："
            "请确认仓库里的 data/ 目录齐全"
        )
    if images < DEMO_IMAGE_MIN:
        fail(f"示例照片不足（{images} < {DEMO_IMAGE_MIN}）：请确认 data/demo/step1_images/ 齐全")


def build_bundle(python: str, log: Path) -> Path:
    note("PyInstaller 打包（首次构建可能需要数分钟）")
    # 上一轮构建如果被中断，dist 里会留下半成品，PyInstaller 再往里写会直接报错
    # （与 build_macos.sh / build_linux.sh 里的清理同理），先清掉保证可重复构建。
    stale = DIST_DIR / APP_NAME
    if stale.exists():
        print(f"    清理上一轮产物：{stale.relative_to(REPO)}")
        shutil.rmtree(stale, ignore_errors=True)
    run(
        [
            python,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--workpath",
            "build/pyinstaller",
            "--distpath",
            "dist",
            "packaging/GenoPhe3D.spec",
        ],
        log=log,
        env={"PYINSTALLER_CONFIG_DIR": str(BUILD_DIR / "pyinstaller-cache")},
    )
    executable = DIST_DIR / APP_NAME / f"{APP_NAME}.exe"
    if not executable.is_file():
        fail(f"PyInstaller 没有生成 {executable.relative_to(REPO)}（日志：{log}）")
    print(f"    日志：{log.relative_to(REPO)}")
    return executable


def smoke_test(
    executable: Path, version: str, *, probe: bool = True, log: Path | None = None
) -> None:
    """先跑一遍 ``--version`` 与 ``--probe-env``。

    安装包用 lzma2 死压 2–3 GB 可能要好几分钟到几十分钟，先确认「程序能启动、
    打包内的依赖齐全」再进那一步，失败就不用白等。
    """
    note("运行打包后的程序自检：--version")
    lines = run([executable, "--version"], capture=True, log=log)
    text = "\n".join(lines)
    if f"{APP_NAME} {version}" not in text:
        fail(f"{executable.name} --version 输出异常：{text.strip()!r}")
    print(f"    可以正常启动：{text.strip().splitlines()[-1] if text.strip() else ''}")

    if not probe:
        return
    note("运行打包后的程序自检：--probe-env（打包内分析环境）")
    lines = run([executable, "--probe-env"], capture=True, log=log)
    report = None
    for line in reversed(lines):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                candidate = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict) and "modules" in candidate:
                report = candidate
                break
    if report is None:
        for line in lines[-20:]:
            print(f"    | {line}")
        fail("--probe-env 没有输出可解析的自检 JSON")

    modules = report.get("modules", {})
    missing = [name for name, info in modules.items() if not info.get("ok")]
    shown = "、".join(f"{name} {info.get('version') or '?'}" for name, info in sorted(modules.items()))
    print(f"    依赖自检：{shown}")
    if missing:
        fail("打包内依赖缺失：" + "、".join(missing))


def registry_iscc_candidates() -> list[Path]:
    """从注册表里找 Inno Setup 的安装位置（Chocolatey / 官方安装包都覆盖）。"""
    if sys.platform != "win32":
        return []
    try:
        import winreg
    except ImportError:  # pragma: no cover - 非 Windows
        return []

    uninstall_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    roots = (
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
        (winreg.HKEY_CURRENT_USER, 0),
    )
    found: list[Path] = []
    for hive, flag in roots:
        try:
            with winreg.OpenKey(hive, uninstall_key, 0, winreg.KEY_READ | flag) as key:
                count = winreg.QueryInfoKey(key)[0]
                for index in range(count):
                    try:
                        name = winreg.EnumKey(key, index)
                    except OSError:
                        continue
                    if "inno" not in name.lower():
                        continue
                    with winreg.OpenKey(key, name) as item:
                        for value_name in ("InstallLocation", "UninstallString"):
                            try:
                                value, _ = winreg.QueryValueEx(item, value_name)
                            except OSError:
                                continue
                            target = Path(str(value).strip().strip('"').split('"')[0])
                            found.append(target if target.is_dir() else target.parent)
        except OSError:
            continue
    return [directory / "ISCC.exe" for directory in found]


def find_iscc() -> Path | None:
    """定位 Inno Setup 6 的命令行编译器 ISCC.exe。"""
    candidates: list[Path] = []
    override = os.environ.get("GENOPHE3D_ISCC")
    if override:
        candidates.append(Path(override))
    for name in ("ISCC.exe", "iscc", "iscc.exe"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432"):
        root = os.environ.get(variable)
        if root:
            candidates.append(Path(root) / "Inno Setup 6" / "ISCC.exe")
    candidates += [
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
        Path(r"C:\ProgramData\chocolatey\bin\ISCC.exe"),
    ]
    candidates += registry_iscc_candidates()

    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:  # pragma: no cover - 权限异常
            continue
    return None


def iscc_version(iscc: Path) -> tuple[int, ...]:
    """读取 ISCC 版本号（不带参数运行时会打印用法与版本）。"""
    lines = run([iscc], capture=True, check=False)
    found = re.search(r"(\d+\.\d+(?:\.\d+)?)", "\n".join(lines))
    if not found:
        return ()
    parts = [int(item) for item in found.group(1).split(".")]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def write_license_file() -> Path:
    """Inno Setup 要求 UTF-8 带 BOM（或 ANSI），否则安装向导里的中文会乱码。"""
    source = REPO / "docs" / "安装说明.txt"
    if not source.is_file():
        fail(f"找不到许可说明文件：{source.relative_to(REPO)}")
    target = BUILD_DIR / "stage" / "license.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8-sig")
    return target


def build_installer(
    iscc: Path,
    version: str,
    icon_file: Path,
    license_file: Path,
    log: Path | None = None,
) -> Path:
    """调用 ISCC 编译安装包，并核对产物确实落在 dist 里。"""
    note(f"用 Inno Setup 生成安装包：{iscc}")
    run(
        [
            iscc,
            f"/DMyAppVersion={version}",
            f"/DMySourceDir={DIST_DIR / APP_NAME}",
            f"/DMyOutputDir={DIST_DIR}",
            f"/DMyIconFile={icon_file}",
            f"/DMyLicenseFile={license_file}",
            str(REPO / "packaging" / "installer_windows.iss"),
        ],
        log=log,
    )
    installer = DIST_DIR / f"{APP_NAME}-{version}-win64-setup.exe"
    if not installer.is_file():
        fail(f"ISCC 没有生成 {installer.relative_to(REPO)}")
    return installer


def make_portable_zip(version: str) -> Path:
    """把绿色版目录压成便携 zip（顶层保留 ``GenoPhe3D/`` 目录）。"""
    note("生成便携压缩包（zip）")
    target = DIST_DIR / f"{APP_NAME}-{version}-win64-portable.zip"
    payload_root = DIST_DIR / APP_NAME
    if not payload_root.is_dir():
        fail(f"缺少绿色版目录：{payload_root.relative_to(REPO)}")
    if target.exists():
        target.unlink()

    files = sorted(item for item in payload_root.rglob("*") if item.is_file())
    # compresslevel=1：里面的 DLL / 模型基本都压过了，级别调高只是白白耗时
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        for item in files:
            archive.write(item, item.relative_to(DIST_DIR).as_posix())
    print(f"    便携包 {len(files)} 个文件 / {target.stat().st_size / 1024 / 1024:.1f} MB")
    return target


def report_artifacts(artifacts: Sequence[Path]) -> None:
    print()
    note("构建完成，产物：")
    for path in artifacts:
        if not path.exists():
            continue
        if path.is_file():
            size = path.stat().st_size / 1024 / 1024
        else:
            size = sum(item.stat().st_size for item in path.rglob("*") if item.is_file()) / 1024 / 1024
        print(f"    {size:9.1f} MB  {path.relative_to(REPO)}")


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------
def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="构建 Windows 版 GenoPhe3D（绿色版目录 + 便携 zip + Inno Setup 安装包）"
    )
    parser.add_argument("--python", default=None, help="构建用的 Python 解释器")
    parser.add_argument("--skip-installer", action="store_true", help="不生成 Inno Setup 安装包")
    parser.add_argument(
        "--require-installer",
        action="store_true",
        help="找不到 Inno Setup 时报错退出（CI 默认行为）",
    )
    parser.add_argument("--skip-zip", action="store_true", help="不生成便携 zip")
    parser.add_argument("--skip-smoke", action="store_true", help="跳过 --version 冒烟测试")
    parser.add_argument("--dry-run", action="store_true", help="只检查环境并打印计划，不真正构建")
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Sequence[str] | None = None) -> int:
    harden_streams()
    args = parse_args(argv)

    python = resolve_python(args.python)
    version = app_version(python)
    require_installer = (
        args.require_installer or env_flag("GENOPHE3D_REQUIRE_INSTALLER") or env_flag("CI")
    )
    skip_installer = args.skip_installer or env_flag("GENOPHE3D_SKIP_INSTALLER")

    if args.dry_run:
        note("计划（--dry-run 不做任何构建）：")
        print(f"    解释器    ：{python}")
        print(f"    平台      ：{sys.platform}")
        print(f"    版本      ：{APP_NAME} {version}")
        print(f"    母本      ：{PAYLOAD_DIR.relative_to(REPO)}")
        print(f"    产物目录  ：{DIST_DIR.relative_to(REPO)}")
        print(f"    安装包    ：{'跳过' if skip_installer else '生成'}"
              f"{'（必需）' if require_installer and not skip_installer else ''}")
        return 0

    if sys.platform != "win32":
        fail("本脚本只能在 Windows 上运行：PyInstaller 不支持跨平台打包")

    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = LOG_DIR / f"build-windows-{stamp}.log"
    note(f"{APP_NAME} {version} · 构建日志：{log.relative_to(REPO)}")

    check_build_deps(python)
    icon = build_icons(python)
    gather_payload(python)
    executable = build_bundle(python, log)
    if not args.skip_smoke:
        smoke_test(executable, version, log=log)

    artifacts = [executable.parent]
    if skip_installer:
        warn("按参数要求跳过安装包（只生成绿色版目录）")
    else:
        iscc = find_iscc()
        if iscc is None:
            message = (
                "没有找到 Inno Setup 6 的 ISCC.exe。请先安装："
                "choco install innosetup -y；或用 GENOPHE3D_ISCC 指定 ISCC.exe 路径；"
                "也可以加 --skip-installer 只生成绿色版。"
            )
            if require_installer:
                fail(message)
            warn(message)
        else:
            tool_version = iscc_version(iscc)
            readable = ".".join(str(item) for item in tool_version) if tool_version else "未知"
            if tool_version and tool_version < (6, 3, 0):
                fail(
                    f"Inno Setup {readable} 版本过旧：安装脚本用到 "
                    "ArchitecturesAllowed=x64compatible（需要 6.3+）。"
                    "请执行 choco upgrade innosetup -y 后重试。"
                )
            print(f"    Inno Setup 版本：{readable}")
            artifacts.append(
                build_installer(iscc, version, icon, write_license_file(), log=log)
            )

    if not args.skip_zip:
        artifacts.append(make_portable_zip(version))

    report_artifacts(artifacts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
