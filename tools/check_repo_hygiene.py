#!/usr/bin/env python3
"""仓库体检：核心文件必须入库，大型非核心文件不得入库。

用法::

    python tools/check_repo_hygiene.py [--verbose]     # 完整审计（本地用）
    python tools/check_repo_hygiene.py --ci            # 只查「构建必需文件是否入库」

三项检查：

1. **核心文件已跟踪**：源码、配置、打包脚本、文档，以及「安装包母本」``data/``。
   少任何一个，远程打包（CI 首次检出）就会失败，所以这里逐个点名；
2. **大型非核心文件未入库**：单文件超过 ``MAX_ELSEWHERE_MB``（默认 60 MB）的只允许
   出现在 ``data/``（模型权重、示例照片等打包必需内容）里；任何已跟踪文件都不得
   超过 GitHub 的 100 MB 硬上限；
3. **非核心目录没被强制入库**：``build/``、``dist/``、四个原始分析目录、``RefUI/``、
   ``__pycache__``、``.DS_Store`` 等。

``--ci`` 只跑第 1 项：CI 需要的是「构建不会再因为缺文件而失败」，而第 2/3 项属于
仓库数据策略（要不要把原始分析目录、结果归档留在库里），需要人来决定，
不该拦住打包。完整审计请在本机不带 ``--ci`` 运行。

返回码非 0 表示需要处理。
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Iterable, Sequence

REPO = Path(__file__).resolve().parents[1]

#: 单文件超过此大小便只允许待在 data/（安装包母本）里
MAX_ELSEWHERE_MB = 60.0
#: GitHub 单文件硬上限（超过会被拒收）
HARD_LIMIT_MB = 100.0
#: 安装包母本目录：这里的大文件是打包必需的
PAYLOAD_PREFIX = "data/"

#: 必须入库的文件（相对仓库根目录）
REQUIRED_FILES: tuple[str, ...] = (
    ".gitattributes",
    ".gitignore",
    "README.md",
    # 2026-09-21「Update folders」把这两份文件搬了家：清单跟着改成实际路径，
    # 否则体检会在构建之前就报「核心文件未入库」，三个平台的 CI 都跑不到打包。
    "docs/GenoPhe3D.md",
    "launch/start_genophe3d.py",
    "environment.yml",
    "requirements-build.txt",
    "requirements-gui.txt",
    ".github/workflows/build-desktop.yml",
    "docs/BUILD.md",
    "docs/安装说明.txt",
    "genophe3d/cli.py",
    "packaging/spec/_common.py",
    "packaging/spec/macos.spec",
    "packaging/spec/windows.spec",
    "packaging/spec/linux.spec",
    "packaging/launcher.py",
    "packaging/make_icons.py",
    "packaging/gen_logo.py",
    "packaging/entitlements.plist",
    "packaging/installer_windows.iss",
    "packaging/build_macos.sh",
    "packaging/build_linux.sh",
    "packaging/build_windows.py",
    "packaging/build_windows.bat",
    "packaging/verify_bundle.py",
    "packaging/verify_macos.sh",
    "tools/gather_payload.py",
    "tools/ci_check.py",
    "tools/check_repo_hygiene.py",
)

#: 必须入库的目录及其最低要求（目录 → (最少文件数, 必须全部入库的后缀)）
REQUIRED_DIRS: dict[str, tuple[int, str | None]] = {
    "genophe3d": (40, ".py"),
    "data/builtin": (10, None),
    "data/demo/step1_images": (20, ".png"),
}

#: 这些目录一旦被跟踪就是事故（体积大且都能重新生成/不属于仓库）
FORBIDDEN_PREFIXES: tuple[str, ...] = (
    "build/",
    "dist/",
    "RefUI/",
    ".genophe3d/",
    "step1_image_segmentation/",
    "step2_color_calibration/",
    "step3_phenotype_prediction/",
    "step4_model_interpretation/",
)
FORBIDDEN_PARTS: tuple[str, ...] = ("/__pycache__/",)
FORBIDDEN_NAMES: tuple[str, ...] = (".DS_Store",)
FORBIDDEN_SUFFIXES: tuple[str, ...] = (".pyc", ".pyo", ".dmg", ".exe", ".zip", ".tar.gz")

#: 这些目录必须被 .gitignore 覆盖（用 git check-ignore 反向验证）
IGNORED_SAMPLES: tuple[str, ...] = (
    "build/x.log",
    "dist/GenoPhe3D-1.2.0-macOS.dmg",
    ".genophe3d/data/README.txt",
    "RefUI/reference.png",
    "step1_image_segmentation/raw.npy",
    "__pycache__/x.pyc",
    ".DS_Store",
)


def git(*args: str, check: bool = True) -> str:
    completed = subprocess.run(
        ["git", *args],
        cwd=REPO,
        capture_output=True,
        # 必须显式指定 UTF-8：Windows 上 Python 默认按系统代码页（cp1252）解码子进程
        # 输出，而 git 输出的路径是 UTF-8 字节 —— 中文文件名（如 docs/安装说明.txt）
        # 会解成 `docs/å®‰è£…è¯´æ˜Ž.txt`，明明入库了也被判成「未入库」。
        encoding="utf-8",
        errors="replace",
    )
    if check and completed.returncode != 0:
        raise SystemExit(f"[错误] git {' '.join(args)} 失败：{completed.stderr.strip()}")
    return completed.stdout


def tracked_files() -> list[str]:
    return [line for line in git("ls-files", "-z").split("\0") if line]


def human(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


class Report:
    def __init__(self) -> None:
        self.failed = 0
        self.passed = 0

    def ok(self, message: str) -> None:
        self.passed += 1
        print(f"[PASS] {message}")

    def bad(self, message: str, detail: Iterable[str] = ()) -> None:
        self.failed += 1
        print(f"[FAIL] {message}")
        for line in detail:
            print(f"       - {line}")


def check_required(report: Report, tracked: Sequence[str]) -> None:
    tracked_set = set(tracked)
    missing = [item for item in REQUIRED_FILES if item not in tracked_set]
    report.bad("核心文件已入库", missing) if missing else report.ok(
        f"核心文件已入库（{len(REQUIRED_FILES)} 个：源码/配置/打包脚本/文档）"
    )

    for directory, (minimum, suffix) in REQUIRED_DIRS.items():
        under = [item for item in tracked if item.startswith(directory + "/")]
        problems = []
        if len(under) < minimum:
            problems.append(f"{directory}/ 只有 {len(under)} 个文件入库（至少 {minimum}）")
        if suffix:
            on_disk = {
                path.relative_to(REPO).as_posix()
                for path in (REPO / directory).rglob(f"*{suffix}")
                if path.is_file()
            }
            untracked = sorted(on_disk - tracked_set)
            if untracked:
                problems.append(f"{directory}/ 下有 {len(untracked)} 个 {suffix} 文件未入库："
                                + "、".join(untracked[:5]))
        if problems:
            report.bad(f"{directory}/ 完整入库", problems)
        else:
            report.ok(f"{directory}/ 完整入库（{len(under)} 个文件）")


def check_forbidden(report: Report, tracked: Sequence[str]) -> None:
    bad: list[str] = []
    for path in tracked:
        if path.startswith(FORBIDDEN_PREFIXES):
            bad.append(f"{path}（非核心目录不该入库）")
        elif any(part in f"/{path}" for part in FORBIDDEN_PARTS):
            bad.append(f"{path}（缓存目录）")
        elif path.rsplit("/", 1)[-1] in FORBIDDEN_NAMES:
            bad.append(f"{path}（系统垃圾文件）")
        elif path.endswith(FORBIDDEN_SUFFIXES):
            bad.append(f"{path}（构建/打包产物）")
    if bad:
        report.bad("没有把非核心大文件/产物提交进来", bad[:10])
    else:
        report.ok(f"没有把非核心大文件/产物提交进来（检查了 {len(tracked)} 个文件）")


def check_sizes(report: Report, tracked: Sequence[str], verbose: bool) -> None:
    sizes: list[tuple[int, str]] = []
    for path in tracked:
        full = REPO / path
        if full.is_file():
            sizes.append((full.stat().st_size, path))
    sizes.sort(reverse=True)

    elsewhere = [
        (size, path)
        for size, path in sizes
        if size > MAX_ELSEWHERE_MB * 1024 * 1024 and not path.startswith(PAYLOAD_PREFIX)
    ]
    oversized = [
        (size, path) for size, path in sizes if size > HARD_LIMIT_MB * 1024 * 1024
    ]
    if elsewhere:
        report.bad(
            f"非 data/ 目录里没有超过 {MAX_ELSEWHERE_MB:.0f} MB 的大文件",
            [f"{human(size)}  {path}" for size, path in elsewhere[:10]],
        )
    else:
        report.ok(f"非 data/ 目录里没有超过 {MAX_ELSEWHERE_MB:.0f} MB 的大文件")
    if oversized:
        report.bad(
            f"没有文件超过 GitHub 的 {HARD_LIMIT_MB:.0f} MB 硬上限",
            [f"{human(size)}  {path}" for size, path in oversized[:5]],
        )
    else:
        report.ok(f"没有文件超过 GitHub 的 {HARD_LIMIT_MB:.0f} MB 硬上限")

    total = sum(size for size, _ in sizes)
    print(f"[INFO] 已跟踪 {len(sizes)} 个文件，合计 {human(total)}")
    if verbose:
        print("[INFO] 最大的 10 个已跟踪文件：")
        for size, path in sizes[:10]:
            print(f"       {human(size):>9}  {path}")


def check_ignore_rules(report: Report) -> None:
    uncovered = [
        sample
        for sample in IGNORED_SAMPLES
        if subprocess.run(
            ["git", "check-ignore", "-q", sample], cwd=REPO, capture_output=True
        ).returncode
        != 0
    ]
    if uncovered:
        report.bad(".gitignore 覆盖了构建产物与原始数据目录", uncovered)
    else:
        report.ok(f".gitignore 覆盖了构建产物与原始数据目录（{len(IGNORED_SAMPLES)} 条抽样）")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查仓库该入库的入库、不该入库的没入库")
    parser.add_argument("--verbose", action="store_true", help="列出最大的已跟踪文件")
    parser.add_argument(
        "--ci",
        action="store_true",
        help="只检查构建必需文件与目录是否入库（跳过仓库数据策略审计）",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    tracked = tracked_files()
    report = Report()
    print(f"==> 仓库体检：{REPO}")
    check_required(report, tracked)
    if args.ci:
        print(
            "[INFO] --ci：只检查构建必需文件；"
            "仓库数据策略审计（非核心目录 / 大文件 / .gitignore 覆盖）已跳过，"
            "本地去掉 --ci 即可看到完整结果。"
        )
    else:
        check_forbidden(report, tracked)
        check_sizes(report, tracked, args.verbose)
        check_ignore_rules(report)

    print()
    if report.failed:
        print(f"=== 有 {report.failed} 项需要处理（通过 {report.passed} 项）===")
        return 1
    print(f"=== 全部通过（{report.passed} 项）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
