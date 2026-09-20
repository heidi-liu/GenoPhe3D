#!/usr/bin/env python3
"""构建前 / 构建后的快速自检（macOS / Windows / Linux 通用）。

三个子命令，覆盖「构建还没开始就能发现的错误」：

* ``configs``   —— 工作流 YAML 能解析、三份 spec 是合法的 Python 且与构建脚本一一对应；
* ``env``       —— 构建环境依赖齐全（按 ``env_check.PROBE_GROUPS`` 分组，每组一个子进程）；
* ``artifacts`` —— 构建产物齐全（按文件名模式逐个核对，缺哪个报哪个）。

``configs`` / ``artifacts`` 只用标准库，可以在装依赖之前跑；``env`` 需要依赖已装好。

为什么要有 ``configs``：曾经出现过 ``packaging/GenoPhe3D.spec`` 被工作流 YAML
整份覆盖的事故 —— 构建脚本、CI 全都正常，只有 PyInstaller 拿到一个 YAML 立刻失败。
这里逐个 spec 做 ``compile()`` + 内容检查，把这类事故挡在构建之前。

用法::

    python tools/ci_check.py configs
    python tools/ci_check.py env
    python tools/ci_check.py artifacts "dist/GenoPhe3D-*-macOS.dmg"
"""

from __future__ import annotations

import argparse
import glob
import os
import subprocess
import sys
from pathlib import Path
from typing import NoReturn, Sequence

REPO = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = REPO / ".github" / "workflows"
SPEC_DIR = REPO / "packaging" / "spec"

#: spec 文件 → 必须调用它的构建脚本
SPEC_OWNERS: dict[str, str] = {
    "macos.spec": "packaging/build_macos.sh",
    "windows.spec": "packaging/build_windows.py",
    "linux.spec": "packaging/build_linux.sh",
}

#: 工作流里必须出现的三个平台 job 名（少一个就说明构建矩阵被删掉了）
REQUIRED_JOBS = ("macos", "windows", "linux")


def note(message: str) -> None:
    print(f"==> {message}", flush=True)


class Report:
    """记录通过 / 失败项，最后统一决定退出码。"""

    def __init__(self) -> None:
        self.problems: list[str] = []
        self.passed = 0

    def ok(self, message: str) -> None:
        self.passed += 1
        print(f"[PASS] {message}")

    def bad(self, message: str) -> None:
        self.problems.append(message)
        print(f"[FAIL] {message}")

    def finish(self) -> int:
        print()
        if self.problems:
            print(f"=== 有 {len(self.problems)} 项需要处理（通过 {self.passed} 项）===")
            return 1
        print(f"=== 全部通过（{self.passed} 项）===")
        return 0


def fail(message: str) -> NoReturn:
    raise SystemExit(f"[失败] {message}")


# ---------------------------------------------------------------------------
# configs：工作流与 spec 可解析
# ---------------------------------------------------------------------------
def _load_yaml(text: str):
    """有 PyYAML 就用它解析；没有（装依赖之前）则返回 None 走兜底检查。"""
    try:
        import yaml
    except ImportError:
        return None
    try:
        return yaml.safe_load(text)
    except Exception as exc:  # noqa: BLE001 - 解析失败就是本次要报的问题
        raise ValueError(str(exc)) from exc


def _check_workflow(path: Path, report: Report) -> None:
    text = path.read_text(encoding="utf-8")
    data = None
    try:
        data = _load_yaml(text)
    except ValueError as exc:
        report.bad(f"{path.name} 不是合法的 YAML：{exc}")
        return

    if data is None:
        # 兜底：PyYAML 还没装（CI 的配置自检跑在装依赖之前）时只做结构性检查
        for key in ("\njobs:", "\nruns-on:", "\nsteps:"):
            if key not in text:
                report.bad(f"{path.name} 缺少 `{key.strip()}`")
                return
        report.ok(f"{path.name} 结构看起来正常（未安装 PyYAML，跳过完整解析）")
        return

    if not isinstance(data, dict):
        report.bad(f"{path.name} 顶层不是映射（mapping）")
        return

    # 注意：YAML 1.1 里裸写的 ``on:`` 会被解析成布尔 True
    if not any(key in data for key in ("on", True)):
        report.bad(f"{path.name} 缺少触发器 `on:`")
        return

    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        report.bad(f"{path.name} 缺少 `jobs:`")
        return

    missing = [name for name in REQUIRED_JOBS if name not in jobs]
    if missing:
        report.bad(f"{path.name} 缺少平台 job：{'、'.join(missing)}")
        return

    for name, job in jobs.items():
        if not isinstance(job, dict):
            report.bad(f"{path.name} 的 job `{name}` 不是映射")
            return
        if "runs-on" not in job:
            report.bad(f"{path.name} 的 job `{name}` 缺少 `runs-on`")
            return
        if name in REQUIRED_JOBS and "steps" not in job:
            report.bad(f"{path.name} 的 job `{name}` 缺少 `steps`")
            return

    report.ok(f"{path.name} 可解析（{len(jobs)} 个 job：{'、'.join(jobs)}）")


def _check_spec(name: str, owner: str, report: Report) -> None:
    path = SPEC_DIR / name
    if not path.is_file():
        report.bad(f"缺少 {path.relative_to(REPO)}")
        return

    text = path.read_text(encoding="utf-8")
    try:
        compile(text, str(path), "exec")
    except SyntaxError as exc:
        report.bad(f"{path.relative_to(REPO)} 不是合法的 Python（第 {exc.lineno} 行：{exc.msg}）")
        return

    # PyInstaller 的 spec 必须有 Analysis(...)；顺带挡住「被别的文件整份覆盖」
    if "Analysis(" not in text:
        report.bad(f"{path.relative_to(REPO)} 里没有 Analysis(...)：可能被别的文件覆盖了")
        return
    if text.lstrip().startswith(("name:", "on:")) or "\njobs:" in text:
        report.bad(f"{path.relative_to(REPO)} 看起来是工作流 YAML，不是 spec")
        return

    owner_path = REPO / owner
    if not owner_path.is_file():
        report.bad(f"{owner} 不存在（{name} 没有构建脚本调用）")
        return
    owner_text = owner_path.read_text(encoding="utf-8")
    expected = f"packaging/spec/{name}"
    if expected not in owner_text:
        report.bad(f"{owner} 没有引用 {expected}")
        return

    report.ok(f"{path.relative_to(REPO)} 可解析，由 {owner} 调用")


def check_configs(_args: argparse.Namespace) -> int:
    report = Report()
    note("配置自检：工作流 YAML 与三份 spec")

    workflows = sorted(list(WORKFLOW_DIR.glob("*.yml")) + list(WORKFLOW_DIR.glob("*.yaml")))
    if not workflows:
        report.bad(f"{WORKFLOW_DIR.relative_to(REPO)} 下没有工作流文件")
    for path in workflows:
        _check_workflow(path, report)

    for name, owner in SPEC_OWNERS.items():
        _check_spec(name, owner, report)

    return report.finish()


# ---------------------------------------------------------------------------
# env：构建环境依赖
# ---------------------------------------------------------------------------
def _probe_groups() -> tuple[tuple[str, ...], ...]:
    """复用应用自己的分组（见 genophe3d/core/env_check.py），拿不到就用兜底清单。"""
    script = (
        "import json, sys\n"
        "sys.path.insert(0, '.')\n"
        "from genophe3d.core.env_check import PROBE_GROUPS\n"
        "print(json.dumps(PROBE_GROUPS))\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script], cwd=str(REPO), capture_output=True, text=True
    )
    if completed.returncode == 0 and completed.stdout.strip():
        import json

        return tuple(tuple(group) for group in json.loads(completed.stdout.strip()))
    return (
        ("numpy", "pandas", "scipy", "sklearn", "cv2", "matplotlib"),
        ("torch", "ultralytics"),
        ("tensorflow", "keras", "shap"),
    )


def _run_child(code: str, argv: Sequence[str], env: dict[str, str]) -> int:
    completed = subprocess.run(
        [sys.executable, "-c", code, *argv], cwd=str(REPO), env=env, text=True
    )
    return completed.returncode


def check_env(_args: argparse.Namespace) -> int:
    report = Report()
    note(f"构建环境自检：{sys.executable}")

    # 每组一个子进程：PyTorch 与 TensorFlow 各带一套 OpenMP 运行时，放在同一个进程里
    # 偶尔会因共享内存竞争崩掉（macOS 上表现为 OMP: System error #0），分组可以避免误报。
    env = os.environ.copy()
    env.setdefault("KMP_USE_SHM", "FALSE")
    for group in _probe_groups():
        print(f"\n--- 依赖组：{' '.join(group)} ---")
        code = (
            "import importlib, sys\n"
            "for name in sys.argv[1:]:\n"
            "    module = importlib.import_module(name)\n"
            "    print('   ', name, getattr(module, '__version__', ''))\n"
        )
        if _run_child(code, group, env) != 0:
            report.bad(f"缺少依赖：{' '.join(group)}（见上面报错）")
        else:
            report.ok(f"依赖齐全：{'、'.join(group)}")

    # 打包必须用 CPU 版 torch：默认 wheel 会拖进约 2.5 GB 的 CUDA 运行库，
    # 既撑爆 Runner 磁盘，也让安装包白白变大。
    code = (
        "import sys, torch\n"
        "print('    torch', torch.__version__, '| CUDA:', torch.version.cuda)\n"
        "sys.exit(1 if torch.version.cuda else 0)\n"
    )
    if _run_child(code, (), env) != 0:
        report.bad("torch 是 CUDA 版：请先装 CPU 版（--extra-index-url .../whl/cpu）")
    else:
        report.ok("torch 是 CPU 版")

    # setuptools >= 81 起不再提供 pkg_resources，PyInstaller 也就不会挂上
    # pyi_rth_pkgres 运行时钩子；一旦它回来，「打包成功、程序一启动就崩」
    # （ModuleNotFoundError: No module named 'backports'）会重现。
    code = (
        "import importlib, sys, warnings\n"
        "warnings.filterwarnings('ignore')\n"
        "try:\n"
        "    importlib.import_module('pkg_resources')\n"
        "except ImportError:\n"
        "    print('    没有 pkg_resources（符合预期）')\n"
        "    sys.exit(0)\n"
        "print('    构建环境里还有 pkg_resources')\n"
        "sys.exit(1)\n"
    )
    if _run_child(code, (), env) != 0:
        report.bad("构建环境里仍有 pkg_resources（setuptools 版本过旧）")
    else:
        report.ok("没有 pkg_resources（setuptools >= 81）")

    return report.finish()


# ---------------------------------------------------------------------------
# artifacts：构建产物齐全
# ---------------------------------------------------------------------------
def _describe(path: Path) -> str:
    if path.is_file():
        size = path.stat().st_size / 1024 / 1024
    else:
        size = sum(item.stat().st_size for item in path.rglob("*") if item.is_file()) / 1024 / 1024
    return f"{size:9.1f} MB  {path}"


def check_artifacts(args: argparse.Namespace) -> int:
    report = Report()
    note("产物核对（缺文件立刻报错，不留到 upload-artifact）")
    for pattern in args.patterns:
        matches = sorted(Path(item) for item in glob.glob(pattern, recursive=True))
        matches = [item for item in matches if item.exists()]
        if not matches:
            report.bad(f"缺少产物：{pattern}")
            continue
        for item in matches:
            print(f"       {_describe(item)}")
        report.ok(f"产物齐全：{pattern}（{len(matches)} 个）")
    return report.finish()


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------
def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="构建前 / 构建后的快速自检")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("configs", help="工作流 YAML 与 spec 是否可解析、一一对应")
    sub.add_parser("env", help="构建依赖是否齐全（需要依赖已安装）")
    artifacts = sub.add_parser("artifacts", help="构建产物是否齐全")
    artifacts.add_argument("patterns", nargs="+", help="产物文件名模式，例如 dist/GenoPhe3D-*.dmg")
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    handlers = {"configs": check_configs, "env": check_env, "artifacts": check_artifacts}
    handler = handlers.get(args.command)
    if handler is None:  # pragma: no cover - argparse 已限制取值
        fail(f"未知子命令：{args.command}")
    if args.command == "artifacts" and not args.patterns:
        fail("artifacts 需要至少一个文件名模式")
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
