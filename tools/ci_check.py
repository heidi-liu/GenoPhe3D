#!/usr/bin/env python3
"""构建前 / 构建后的快速自检（macOS / Windows / Linux 通用）。

三个子命令，覆盖「构建还没开始就能发现的错误」：

* ``configs``   —— 工作流 YAML 能解析、三份 spec 是合法的 Python 且与构建脚本一一对应；
* ``env``       —— 构建环境依赖齐全（按 ``env_check.PROBE_GROUPS`` 分组，每组一个子进程）；
* ``specs``     —— 干跑三份 spec 的代码体（用桩替代 PyInstaller，不需要目标平台）；
* ``artifacts`` —— 构建产物齐全（按文件名模式逐个核对，缺哪个报哪个）。

``configs`` / ``artifacts`` 只用标准库，可以在装依赖之前跑；``env`` 需要依赖已装好。

为什么要有 ``configs``：曾经出现过 ``packaging/GenoPhe3D.spec`` 被工作流 YAML
整份覆盖的事故 —— 构建脚本、CI 全都正常，只有 PyInstaller 拿到一个 YAML 立刻失败。
这里逐个 spec 做 ``compile()`` + 内容检查，把这类事故挡在构建之前。

为什么要有 ``specs``：``configs`` 只能查语法（``compile()``），查不出 NameError 这类
「编译得过、执行才炸」的错误。``specs`` 用桩类替代 ``Analysis/EXE/COLLECT/BUNDLE``
真正执行一遍 spec 代码体，于是**在 macOS 上也能验证 windows.spec / linux.spec**
（PyInstaller 不能跨平台打包，但 spec 代码本身与平台无关）。

用法::

    python tools/ci_check.py configs
    python tools/ci_check.py env
    python tools/ci_check.py specs
    python tools/ci_check.py artifacts "dist/GenoPhe3D-*-macOS.dmg"
"""

from __future__ import annotations

import argparse
import contextlib
import glob
import os
import re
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
        self.warnings: list[str] = []
        self.passed = 0

    def ok(self, message: str) -> None:
        self.passed += 1
        print(f"[PASS] {message}")

    def warn(self, message: str) -> None:
        self.warnings.append(message)
        print(f"[WARN] {message}")

    def bad(self, message: str) -> None:
        self.problems.append(message)
        print(f"[FAIL] {message}")

    def finish(self) -> int:
        print()
        if self.warnings:
            print(f"（另有 {len(self.warnings)} 条提示，不影响结果）")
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


def _split_jobs(text: str) -> dict[str, str]:
    """按缩进把工作流文本切成 ``job 名 → 该 job 的文本块``。

    纯标准库实现：CI 里的配置自检跑在**装依赖之前**（那时没有 PyYAML），
    所以兜底路径必须自己能把 ``jobs:`` 后面的二级键切出来。切不出来就返回空字典，
    由调用方报「缺少顶层 jobs: 或缩进异常」。
    """
    found = re.search(r"^jobs:[ \t]*$", text, re.M)
    if not found:
        return {}
    tail = text[found.end() :]
    stop = re.search(r"^\S", tail, re.M)  # 下一个顶层键（顶格）
    block = tail[: stop.start()] if stop else tail

    keys = list(re.finditer(r"^  ([A-Za-z0-9_.\-]+):[ \t]*$", block, re.M))
    jobs: dict[str, str] = {}
    for index, item in enumerate(keys):
        end = keys[index + 1].start() if index + 1 < len(keys) else len(block)
        jobs[item.group(1)] = block[item.end() : end]
    return jobs


def _structural_problems(text: str) -> list[str]:
    """不依赖 PyYAML 的结构检查，返回问题清单。"""
    problems: list[str] = []
    if not re.search(r'^["\']?on["\']?:[ \t]*$', text, re.M):
        problems.append("缺少触发器 `on:`")
    jobs = _split_jobs(text)
    if not jobs:
        problems.append("解析不到任何 job（缺少顶层 `jobs:` 或缩进异常）")
        return problems

    missing = [name for name in REQUIRED_JOBS if name not in jobs]
    if missing:
        problems.append("缺少平台 job：" + "、".join(missing))
    for name, body in jobs.items():
        if not re.search(r"^\s+runs-on[ \t]*:", body, re.M):
            problems.append(f"job `{name}` 缺少 `runs-on:`")
        elif name in REQUIRED_JOBS and not re.search(r"^\s+steps[ \t]*:", body, re.M):
            problems.append(f"job `{name}` 缺少 `steps:`")
    return problems


def _check_workflow(path: Path, report: Report) -> None:
    text = path.read_text(encoding="utf-8")

    # 第一层：不依赖第三方库的结构检查（CI 走的就是这一层）
    problems = _structural_problems(text)

    # 第二层：装了 PyYAML 再额外做一次真实解析（本地与装完依赖之后）
    data = None
    try:
        data = _load_yaml(text)
    except ValueError as exc:
        problems.append(f"不是合法的 YAML：{exc}")
    if data is not None:
        if not isinstance(data, dict):
            problems.append("顶层不是映射（mapping）")
        else:
            # 注意：YAML 1.1 里裸写的 ``on:`` 会被解析成布尔 True
            if not any(key in data for key in ("on", True)):
                problems.append("缺少触发器 `on:`")
            parsed = data.get("jobs")
            if not isinstance(parsed, dict) or not parsed:
                problems.append("缺少 `jobs:`")
            else:
                for name in REQUIRED_JOBS:
                    if name not in parsed:
                        problems.append(f"缺少平台 job：{name}")

    # 工作流里引用到的仓库脚本必须真的存在（改名后忘了改工作流就会在这里报）
    for script in sorted(set(re.findall(r"(?:tools|packaging)/[A-Za-z0-9_./\-]+\.(?:py|sh)", text))):
        if not (REPO / script).is_file():
            problems.append(f"引用了不存在的脚本：{script}")

    if problems:
        for item in problems:
            report.bad(f"{path.name}：{item}")
        return

    jobs = _split_jobs(text)
    parsed_note = "YAML 已完整解析" if data is not None else "未装 PyYAML，仅做结构检查"
    report.ok(f"{path.name} 正常（{len(jobs)} 个 job：{'、'.join(jobs)}；{parsed_note}）")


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
        [sys.executable, "-c", script],
        cwd=str(REPO),
        capture_output=True,
        # 显式 UTF-8：子进程输出里可能有中文（报错信息），Windows 上默认按代码页解码
        # 会乱码甚至直接抛 UnicodeDecodeError。
        encoding="utf-8",
        errors="replace",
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

    # ``--probe-env`` 后面的模块名必须被原样转发：界面按组探测（每个子进程只加载一类
    # 框架，见 env_check.PROBE_GROUPS）完全依赖它。2026-09-21 合并命令行分派表时丢过
    # 一次名字，后果是每个子进程同时加载 torch 与 TensorFlow —— macOS 上会撞上 OpenMP
    # 共享内存冲突，界面自检在那一步长时间卡住（CI 表现为超时）。这里把契约钉住。
    code = (
        "import contextlib, io, json, sys\n"
        "sys.path.insert(0, '.')\n"
        "from genophe3d.cli import dispatch\n"
        "buf = io.StringIO()\n"
        "with contextlib.redirect_stdout(buf):\n"
        "    exit_code = dispatch(['GenoPhe3D', '--probe-env', 'numpy', 'pandas'])\n"
        "modules = sorted(json.loads(buf.getvalue().strip().splitlines()[-1])['modules'])\n"
        "print('    --probe-env numpy pandas ->', modules, '（退出码', exit_code, '）')\n"
        "sys.exit(0 if modules == ['numpy', 'pandas'] and exit_code == 0 else 1)\n"
    )
    if _run_child(code, (), env) != 0:
        report.bad("--probe-env 没有按参数只探测指定模块（分组探测与界面自检都依赖它）")
    else:
        report.ok("--probe-env 按参数分组探测")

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

    # pkg_resources 一旦被 PyInstaller 收进依赖图，它就会挂上 pyi_rth_pkgres
    # 运行时钩子（见 PyInstaller/hooks/rthooks.dat），历史上正是它让
    # 「打包成功、程序一启动就报 ModuleNotFoundError: No module named 'backports'」。
    #
    # 但真正起保护作用的是 spec：_common.py 的 EXCLUDES 里显式排除了 pkg_resources，
    # PyInstaller 根本不会收集它（构建日志里 pkg_resources 出现 0 次），也就不会挂那个
    # 运行时钩子。因此这里**只提示、不作为失败**：Runner 镜像（尤其是 macOS 的
    # /Users/runner/Library/... 用户级 site-packages）里常常留着旧 setuptools 的
    # 残留副本，导入得到它并不代表打包会出问题，卡在这里只会把 CI 拦死。
    code = (
        "import importlib, importlib.metadata as md, sys, warnings\n"
        "warnings.filterwarnings('ignore')\n"
        "def version():\n"
        "    try:\n"
        "        return md.version('setuptools')\n"
        "    except Exception:\n"
        "        return '未知'\n"
        "try:\n"
        "    module = importlib.import_module('pkg_resources')\n"
        "except ImportError:\n"
        "    print('    没有 pkg_resources（setuptools %s）' % version())\n"
        "    sys.exit(0)\n"
        "print('    能导入 pkg_resources：%s' % getattr(module, '__file__', '?'))\n"
        "print('    setuptools %s' % version())\n"
        "sys.exit(2)\n"
    )
    code_result = _run_child(code, (), env)
    if code_result == 0:
        report.ok("构建环境里没有 pkg_resources")
    elif code_result == 2:
        report.warn(
            "构建环境里能导入 pkg_resources（多为 Runner 镜像里的残留副本）——"
            "不影响打包：packaging/spec/_common.py 的 EXCLUDES 显式排除了它，"
            "PyInstaller 不会收集，也就不会挂 pyi_rth_pkgres 运行时钩子"
        )
    else:
        report.bad(f"pkg_resources 探测子进程异常退出（退出码 {code_result}）")

    return report.finish()


# ---------------------------------------------------------------------------
# artifacts：构建产物齐全
# ---------------------------------------------------------------------------
class _SpecStub:
    """替代 PyInstaller 的 ``Analysis/PYZ/EXE/COLLECT/BUNDLE``，只记录调用参数。"""

    def __init__(self, *args, **kwargs):
        self.args, self.kwargs = args, kwargs
        self.name = kwargs.get("name", "")
        self.pure, self.zipped_data, self.scripts, self.zipfiles = [], [], [], []
        self.binaries, self.datas = [], []
        self.calls.append((self.role, dict(kwargs)))

    #: 由 _spec_stubs() 生成的子类填写，分别是 Analysis / PYZ / EXE / COLLECT / BUNDLE
    role = "_SpecStub"
    calls: list = []


def _spec_stubs() -> dict[str, type]:
    """PyInstaller 在 spec 里注入的五个目标类，各自一个子类以便区分调用来源。"""
    return {role: type(role, (_SpecStub,), {"role": role}) for role in
            ("Analysis", "PYZ", "EXE", "COLLECT", "BUNDLE")}


def _dry_run_spec(path: Path, common) -> list[tuple[str, dict]]:
    """执行一份 spec，返回它调用过的 PyInstaller 目标列表。"""
    namespace = {
        "SPECPATH": str(path.parent),
        "__name__": "spec",
        "os": os,
        **_spec_stubs(),
    }
    _SpecStub.calls = []
    with _stub_collection(common):
        exec(compile(path.read_bytes(), str(path), "exec"), namespace)
    return list(_SpecStub.calls)


@contextlib.contextmanager
def _stub_collection(common):
    """把真实的依赖收集换成空列表：干跑只验证 spec 代码体，不重复收集依赖。

    真实收集由各平台的构建（PyInstaller 全流程）负责，这里没必要把 torch /
    tensorflow 再 import 一遍，那样每次检查要等好几分钟。
    """
    original = common.analysis_inputs
    common.analysis_inputs = lambda *args, **kwargs: ([], [], [], [])
    try:
        yield
    finally:
        common.analysis_inputs = original


def check_specs(_args: argparse.Namespace) -> int:
    report = Report()
    note("spec 干跑（用桩替代 PyInstaller，三份 spec 的代码体都执行一遍）")

    if str(SPEC_DIR) not in sys.path:
        sys.path.insert(0, str(SPEC_DIR))
    try:
        import _common  # noqa: PLC0415 - 需要已安装构建依赖
    except ImportError as exc:
        fail(f"需要先安装构建依赖（PyInstaller）才能干跑 spec：{exc}")

    for name in SPEC_OWNERS:
        path = SPEC_DIR / name
        if not path.is_file():
            report.bad(f"缺少 {path.relative_to(REPO)}")
            continue
        try:
            calls = _dry_run_spec(path, _common)
        except Exception as exc:  # noqa: BLE001 - 任何异常都是要报出来的问题
            report.bad(f"{name} 干跑失败：{type(exc).__name__}: {exc}")
            continue

        kinds = [kind for kind, _ in calls]
        want_bundle = name == "macos.spec"
        problems: list[str] = []
        if kinds[:1] != ["Analysis"] or "EXE" not in kinds or "COLLECT" not in kinds:
            problems.append(f"目标调用顺序异常：{kinds}")
        if ("BUNDLE" in kinds) != want_bundle:
            problems.append("应该" + ("有" if want_bundle else "没有") + f" BUNDLE（实际 {kinds}）")

        kwargs = {kind: options for kind, options in calls}
        exe, coll = kwargs.get("EXE", {}), kwargs.get("COLLECT", {})
        if exe.get("name") != "GenoPhe3D" or coll.get("name") != "GenoPhe3D":
            problems.append(f"产物名不是 GenoPhe3D：EXE={exe.get('name')} COLLECT={coll.get('name')}")
        want_strip = name != "windows.spec"
        if bool(exe.get("strip")) != want_strip or bool(coll.get("strip")) != want_strip:
            problems.append(f"strip 设置不符（期望 {want_strip}）")

        icon = exe.get("icon")
        want_suffix = {"macos.spec": ".icns", "windows.spec": ".ico"}.get(name)
        if want_suffix and icon and not str(icon).endswith(want_suffix):
            problems.append(f"图标不是 {want_suffix}：{icon}")
        if name == "linux.spec" and icon:
            problems.append(f"Linux 不该设置 EXE 图标：{icon}")

        if problems:
            report.bad(f"{name}：" + "；".join(problems))
        else:
            report.ok(f"{name} 干跑通过（{' → '.join(kinds)}）")

    return report.finish()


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
    sub.add_parser("specs", help="干跑三份 spec 的代码体（需要依赖已安装）")
    artifacts = sub.add_parser("artifacts", help="构建产物是否齐全")
    artifacts.add_argument("patterns", nargs="+", help="产物文件名模式，例如 dist/GenoPhe3D-*.dmg")
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    handlers = {
        "configs": check_configs,
        "env": check_env,
        "specs": check_specs,
        "artifacts": check_artifacts,
    }
    handler = handlers.get(args.command)
    if handler is None:  # pragma: no cover - argparse 已限制取值
        fail(f"未知子命令：{args.command}")
    if args.command == "artifacts" and not args.patterns:
        fail("artifacts 需要至少一个文件名模式")
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
