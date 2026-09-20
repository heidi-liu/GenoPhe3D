"""分析环境自检。

界面在启动后会在后台线程里用一个子进程探测当前 Python 解释器是否具备每一步
所需的依赖（NumPy / OpenCV / PyTorch / Ultralytics / TensorFlow / SHAP / Matplotlib），
并把结果以"步骤 → 状态"的形式展示，避免用户点了运行才发现缺包。

打包运行时不需要用户指定解释器：探测子进程就是应用程序本身
（``GenoPhe3D --probe-env``），检测结果即随程序分发的运行环境。
"""

from __future__ import annotations

import json
import os
import sys
import subprocess
from dataclasses import dataclass, field
from typing import Iterable

from ..i18n import tr
from . import runtime

#: 各步骤需要的第三方模块
#:
#: ``tensorflow`` 与 ``keras`` 必须分开列：TensorFlow 2.15 里 ``tensorflow.keras``
#: 是惰性加载的，只 ``import tensorflow`` 并不能证明 Keras 可用（打包时如果漏掉
#: ``keras.applications`` 之类的子模块，自检会通过、真正跑 Step 3/4 才报
#: ``ImportError``）。这里显式 ``import keras``，让自检与
#: ``from tensorflow.keras import layers`` 走同一条代码路径。
STEP_MODULES: dict[str, tuple[str, ...]] = {
    "step1": ("numpy", "cv2", "torch", "ultralytics"),
    "step2": ("numpy", "pandas", "scipy", "sklearn"),
    "step3": ("numpy", "pandas", "tensorflow", "keras", "sklearn"),
    "step4": ("numpy", "pandas", "tensorflow", "keras", "shap"),
    "plots": ("numpy", "pandas", "matplotlib"),
}

MODULE_LABELS = {
    "numpy": "NumPy",
    "pandas": "pandas",
    "scipy": "SciPy",
    "sklearn": "scikit-learn",
    "cv2": "OpenCV",
    "torch": "PyTorch",
    "ultralytics": "Ultralytics YOLO",
    "tensorflow": "TensorFlow",
    "keras": "Keras",
    "shap": "SHAP",
    "matplotlib": "Matplotlib",
}

#: 自检分组：PyTorch 与 TensorFlow 各带一套 OpenMP 运行时，放进同一个进程偶尔会因为
#: 争抢 POSIX 共享内存而崩掉（macOS 上表现为 ``OMP: System error #0``）。分组探测
#: 让每个子进程只加载一类框架，从根上避免这种误报。
PROBE_GROUPS: tuple[tuple[str, ...], ...] = (
    ("numpy", "pandas", "scipy", "sklearn", "cv2", "matplotlib"),
    ("torch", "ultralytics"),
    ("tensorflow", "keras", "shap"),
)

PROBE_SCRIPT = r"""
import importlib
import json
import os
import platform
import sys

# 让这个探测进程不去用 POSIX 共享内存，避免与分析框架的 OpenMP 抢资源
os.environ.setdefault("KMP_USE_SHM", "FALSE")

modules = %s
result = {
    "python": sys.executable,
    "python_version": platform.python_version(),
    "platform": platform.platform(),
    "modules": {},
}
for name in modules:
    entry = {"ok": False, "version": ""}
    try:
        module = importlib.import_module(name)
        entry["ok"] = True
        entry["version"] = str(getattr(module, "__version__", "")) or "installed"
    except Exception as exc:  # noqa: BLE001 - 需要把失败原因带回界面
        entry["error"] = f"{type(exc).__name__}: {exc}"
    result["modules"][name] = entry
print(json.dumps(result, ensure_ascii=False))
"""


@dataclass
class StepEnvironment:
    step: str
    ok: bool
    modules: dict[str, dict] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        if self.ok:
            return "依赖完整"
        return "缺少：" + "、".join(MODULE_LABELS.get(m, m) for m in self.missing)


@dataclass
class EnvironmentReport:
    python: str = ""
    python_version: str = ""
    platform: str = ""
    modules: dict[str, dict] = field(default_factory=dict)
    error: str = ""
    detail: str = ""
    #: 探测时用到的环境变量方案（诊断用，例如「分组 0 用默认环境」）
    notes: list[str] = field(default_factory=list)
    #: True 表示「子进程根本没跑起来」（例如 OpenMP 共享内存冲突），
    #: 并不代表缺少依赖，界面应按「未检测」而不是「缺包」提示。
    probe_failed: bool = False

    def step(self, step_key: str) -> StepEnvironment:
        required = STEP_MODULES.get(step_key, ())
        missing = [name for name in required if not self.modules.get(name, {}).get("ok")]
        return StepEnvironment(
            step=step_key,
            ok=not missing and not self.error,
            modules={name: self.modules.get(name, {}) for name in required},
            missing=missing,
        )

    @property
    def all_ok(self) -> bool:
        return all(self.step(key).ok for key in STEP_MODULES)


def _probe_argv(python_executable: str) -> list[str]:
    """构造探测命令（源码运行 → 指定解释器；打包运行 → 程序自身）。"""
    if runtime.is_frozen():
        return runtime.probe_command()
    return [python_executable or runtime.executable(), "-m", "genophe3d.core.env_check"]


def probe(python_executable: str = "", timeout: float = 120.0) -> EnvironmentReport:
    """探测依赖；任何异常都转换为可展示的报告。"""
    # 与界面启动分析子进程时使用完全相同的环境变量（含 OpenMP 兼容开关），
    # 否则打包后在 macOS 上可能出现 "OMP: System error #0" 之类的偶发中断。
    merged = EnvironmentReport(python=python_executable)
    variants = _probe_variants()
    for index, group in enumerate(PROBE_GROUPS):
        last: EnvironmentReport | None = None
        for label, env, timeout_scale in variants:
            report = _probe_group(group, env, timeout * timeout_scale, python_executable)
            if not report.error:
                merged.modules.update(report.modules)
                merged.python = report.python or merged.python
                merged.python_version = report.python_version or merged.python_version
                merged.platform = report.platform or merged.platform
                merged.notes.append(f"group{index}:{label}")
                last = None
                break
            last = report
        if last is not None and _looks_like_runtime_error(last):
            # 子进程被 OpenMP 共享内存之类的运行时问题挡住时，改用系统 shell 启动一次：
            # 部分环境下（GUI 程序直接 fork/exec）多一层 shell 能绕开该冲突。
            wrapped = _probe_group_via_shell(group, variants[0][1], timeout, python_executable)
            if not wrapped.error:
                merged.modules.update(wrapped.modules)
                merged.python = wrapped.python or merged.python
                merged.python_version = wrapped.python_version or merged.python_version
                merged.platform = wrapped.platform or merged.platform
                merged.notes.append(f"group{index}:shell")
                last = None
            else:
                last = wrapped
        if last is None:
            continue
        # 这一组所有方案都失败：保留最后一次的错误与输出，供界面与日志展示
        merged.modules.update({name: {"ok": False, "error": last.error} for name in group})
        merged.error = merged.error or last.error
        if last.detail:
            merged.detail = (merged.detail + "\n" + last.detail).strip()
        if _looks_like_runtime_error(last):
            merged.probe_failed = True
    return merged


def _looks_like_runtime_error(report: "EnvironmentReport") -> bool:
    """失败是不是 OpenMP / 共享内存这类「子进程没跑起来」的问题（而非缺包）。"""
    text = f"{report.error}\n{report.detail}".lower()
    return "omp:" in text or "shm" in text or "kmp" in text


def _probe_variants() -> list[tuple[str, dict[str, str], float]]:
    """自检子进程可用的几套环境（按顺序尝试，成功即止）。

    打包后的程序再启动子进程时，父进程继承下来的一些变量有可能让子进程里的
    OpenMP 运行时初始化失败（``OMP: System error #0`` / ``Can't open SHM``）。
    因此依次尝试：默认环境 → 单线程 + 关闭共享内存 → 原样环境 → 最小环境。
    """
    base = runtime.clean_child_env(dict(os.environ))
    base.update(runtime.child_env())
    single = dict(base)
    single.update({
        "KMP_USE_SHM": "FALSE",
        "OMP_NUM_THREADS": "1",
        "KMP_INIT_AT_FORK": "FALSE",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    })
    raw = dict(os.environ)
    raw.update(runtime.child_env())
    return [
        ("默认环境", base, 1.0),
        ("单线程", single, 1.0),
        ("原样环境", raw, 1.0),
        ("最小环境", runtime.minimal_child_env(), 1.0),
    ]


def _probe_group(
    names: tuple[str, ...],
    env: dict[str, str],
    timeout: float,
    python_executable: str,
) -> EnvironmentReport:
    """探测一组依赖（每个子进程只加载一类框架）。"""
    if runtime.is_frozen():
        argv = [*_probe_argv(python_executable), *names]
    else:
        argv = [*_probe_argv(python_executable), "-c", PROBE_SCRIPT % json.dumps(list(names))]
    return _run_probe(argv, env, timeout, python_executable)


def _probe_group_via_shell(
    names: tuple[str, ...],
    env: dict[str, str],
    timeout: float,
    python_executable: str,
) -> EnvironmentReport:
    """经由系统 shell 再启动一次探测子进程（OpenMP 冲突时的兜底方案）。

    只支持 POSIX（macOS / Linux）：``sh -c 'exec "$@"' sh <程序> <参数…>``
    等于直接启动目标程序，但中间多了一层进程；Windows 上直接返回失败。
    """
    if sys.platform == "win32":
        return EnvironmentReport(error=tr("跳过 shell 兜底（Windows）"))
    if runtime.is_frozen():
        inner = [*_probe_argv(python_executable), *names]
    else:
        inner = [*_probe_argv(python_executable), "-c", PROBE_SCRIPT % json.dumps(list(names))]
    argv = ["/bin/sh", "-c", 'exec "$@"', "sh", *inner]
    return _run_probe(argv, env, timeout, python_executable)


def _run_probe(
    argv: list[str],
    env: dict[str, str],
    timeout: float,
    python_executable: str,
) -> "EnvironmentReport":
    """执行一次探测子进程并把结果解析成报告。"""
    try:
        completed = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            # 探测子进程由 runtime.child_env() 启动，固定 PYTHONIOENCODING=utf-8，
            # 所以这里必须按 UTF-8 解码：Windows 上 Python 默认用系统代码页
            # （cp1252/cp936），遇到中文报错信息会乱码，个别字节还会直接抛
            # UnicodeDecodeError，把「探测子进程」变成一处莫名的崩溃。
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return EnvironmentReport(python=python_executable, error=tr("环境检测超时"))
    except OSError as exc:
        return EnvironmentReport(
            python=python_executable, error=tr("无法启动解释器：{exc}").format(exc=exc))

    if completed.returncode != 0:
        lines = (completed.stderr or completed.stdout or "").strip().splitlines()
        message = lines[-1] if lines else tr("退出码 {code}").format(code=completed.returncode)
        return EnvironmentReport(
            python=python_executable,
            error=message,
            detail="\n".join(lines[-25:]),
        )

    line = ""
    for candidate in reversed(completed.stdout.strip().splitlines()):
        if candidate.strip().startswith("{"):
            line = candidate.strip()
            break
    if not line:
        return EnvironmentReport(python=python_executable, error=tr("环境检测无输出"))
    try:
        payload = json.loads(line)
    except json.JSONDecodeError as exc:
        return EnvironmentReport(python=python_executable, error=tr("环境检测解析失败：{exc}").format(exc=exc))

    return EnvironmentReport(
        python=payload.get("python", python_executable),
        python_version=payload.get("python_version", ""),
        platform=payload.get("platform", ""),
        modules=payload.get("modules", {}),
    )


def describe_modules(modules: Iterable[str]) -> str:
    return "、".join(MODULE_LABELS.get(name, name) for name in modules)


def collect_report(module_names: Iterable[str] | None = None) -> dict:
    """在当前解释器内直接采集依赖信息（供 ``--probe-env`` 子进程入口调用）。

    ``module_names`` 为空时探测全部模块；传入列表时只探测指定的几个（分组探测用）。
    """
    import importlib
    import platform

    # 让这个探测进程不去用 POSIX 共享内存，避免与分析框架的 OpenMP 抢资源
    os.environ.setdefault("KMP_USE_SHM", "FALSE")
    if module_names:
        names = sorted({str(name) for name in module_names})
    else:
        names = sorted({name for mods in STEP_MODULES.values() for name in mods})
    payload: dict = {
        "python": sys.executable,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "frozen": runtime.is_frozen(),
        "modules": {},
    }
    for name in names:
        entry: dict = {"ok": False, "version": ""}
        try:
            module = importlib.import_module(name)
            entry["ok"] = True
            entry["version"] = str(getattr(module, "__version__", "")) or "installed"
        except Exception as exc:  # noqa: BLE001 - 需要把失败原因带回界面
            entry["error"] = f"{type(exc).__name__}: {exc}"
        payload["modules"][name] = entry
    return payload


def main(argv: list[str] | None = None) -> int:
    """子进程入口：``python -m genophe3d.core.env_check [-c <旧版探测脚本>]``。"""
    args = list(sys.argv[1:] if argv is None else argv)
    if "-c" in args:
        script = args[args.index("-c") + 1]
        exec(compile(script, "<probe>", "exec"), {"__name__": "__main__"})  # noqa: S102 - 内部调用
        return 0
    print(json.dumps(collect_report(), ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
