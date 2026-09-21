"""运行环境适配层：源码运行 与 打包（冻结）运行 的差异都收敛在这里。

* **源码运行**：界面通过 ``python -m genophe3d.pipeline.xxx`` 启动分析子进程，
  使用用户在设置里指定的解释器（默认当前解释器）。
* **打包运行**：PyInstaller 生成的应用程序没有独立的 ``python`` 可执行文件，
  因此分析子进程改为重新启动「应用程序本身」，并附带
  ``--run-pipeline <模块名>``；由 :func:`dispatch_pipeline` 在入口处分派。

其余模块只需要调用 :func:`pipeline_command`、:func:`resources_dir`、
:func:`workspace_dir`，不需要关心自己是被打包还是被源码运行。
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import Iterable, Sequence

#: 冻结运行时，用该参数把进程切换为「分析子进程」模式
PIPELINE_FLAG = "--run-pipeline"
#: 冻结运行时，用该参数让进程输出环境自检 JSON
PROBE_FLAG = "--probe-env"

_PACKAGE_DIR = Path(__file__).resolve().parents[1]
_SOURCE_ROOT = _PACKAGE_DIR.parent


# ---------------------------------------------------------------------------
# 基本状态
# ---------------------------------------------------------------------------
def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包后的程序中。"""
    return bool(getattr(sys, "frozen", False))


def executable() -> str:
    """当前可执行文件：源码运行时是解释器，打包运行时时应用程序本身。"""
    return sys.executable or "python3"


def bundle_dir() -> Path:
    """打包后 PyInstaller 的解包目录；源码运行时为仓库根目录。"""
    if is_frozen():
        base = getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base)
        return Path(sys.executable).resolve().parent
    return _SOURCE_ROOT


# ---------------------------------------------------------------------------
# 资源与工作目录
# ---------------------------------------------------------------------------
def resources_dir() -> Path:
    """随程序分发的只读资源目录（模型、默认色卡等）。"""
    if is_frozen():
        return bundle_dir() / "genophe3d" / "resources"
    return _PACKAGE_DIR / "resources"


DEFAULT_WORKSPACE_NAME = "GenoPhe3D"


def workspace_dir() -> Path:
    """默认的可写工作目录。

    源码运行时就是仓库根目录（沿用 step1…step4 的项目结构）；
    打包运行时时使用用户主目录下的 ``GenoPhe3D``，可用环境变量
    ``GENOPHE3D_WORKSPACE`` 覆盖。
    """
    if not is_frozen():
        return _SOURCE_ROOT
    override = workspace_override()
    if override:
        return override
    return Path.home() / DEFAULT_WORKSPACE_NAME


def workspace_override() -> Path | None:
    """``GENOPHE3D_WORKSPACE`` 指定的工作目录（未设置时返回 None）。"""
    value = os.environ.get("GENOPHE3D_WORKSPACE")
    return Path(value).expanduser() if value else None


def scratch_dir() -> Path:
    """进程级临时目录（打包运行时时位于用户缓存目录内）。"""
    override = os.environ.get("GENOPHE3D_SCRATCH")
    if override:
        target = Path(override).expanduser()
    elif is_frozen():
        target = Path(tempfile.gettempdir()) / DEFAULT_WORKSPACE_NAME
    else:
        target = Path(tempfile.gettempdir()) / "genophe3d"
    target.mkdir(parents=True, exist_ok=True)
    return target


# ---------------------------------------------------------------------------
# 子进程命令
# ---------------------------------------------------------------------------
def child_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """子进程（分析步骤与环境自检）统一使用的环境变量。

    * ``KMP_DUPLICATE_LIB_OK``：PyTorch 与 TensorFlow 各带一份 OpenMP 运行时，
      macOS 上同时加载会随机中断进程（``OMP: Error #15`` / ``System error #0``），
      允许重复加载可以避免这种偶发崩溃；
    * ``MPLBACKEND=Agg``：无界面后端，避免绘图时尝试打开窗口；
    * ``YOLO_CONFIG_DIR``：Ultralytics 的配置写到用户目录，保持环境干净。
    """
    env = {
        "PYTHONUNBUFFERED": "1",
        "PYTHONIOENCODING": "utf-8",
        "MPLBACKEND": "Agg",
        "TF_CPP_MIN_LOG_LEVEL": "2",
        "KMP_DUPLICATE_LIB_OK": "TRUE",
        "GENOPHE3D_FROZEN": "1" if is_frozen() else "0",
    }
    if not os.environ.get("YOLO_CONFIG_DIR"):
        env["YOLO_CONFIG_DIR"] = str(Path.home() / ".genophe3d" / "ultralytics")
    if extra:
        env.update({key: str(value) for key, value in extra.items()})
    return env


def minimal_child_env() -> dict[str, str]:
    """只保留启动进程必需的少量环境变量（自检兜底用）。

    某些环境里（例如打包后的 GUI 程序再启动子进程）父进程的某些变量会让
    子进程里的 OpenMP 运行时初始化失败（``OMP: System error #0``）。
    这时用一份「干净」的环境重新试一次，只留 PATH / HOME / TMPDIR 等必要项。
    """
    keep = ("PATH", "HOME", "TMPDIR", "TMP", "TEMP", "LANG", "LC_ALL", "SHELL",
            "USER", "LOGNAME", "TZ", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT")
    env = {key: os.environ[key] for key in keep if os.environ.get(key)}
    env.update(child_env())
    return env


def ensure_openmp_compat() -> None:
    """在界面进程里也设置好兼容环境变量，使所有子进程继承同一套设置。"""
    for key, value in child_env().items():
        os.environ.setdefault(key, value)


#: 冻结运行时应当从子进程环境中剔除的变量前缀。
#: 父进程由 PyInstaller bootloader 设置了 DYLD_* 搜索路径，子进程（同一个可执行
#: 文件）会自己重新设置一遍；两套路径叠加会让 OpenMP 运行时被加载两次，
#: 在 macOS 上表现为随机的 ``OMP: Error #15`` / ``System error #0`` 崩溃。
_DROP_PREFIXES = ("DYLD_", "LD_PRELOAD", "LD_LIBRARY_PATH")
_DROP_EXACT = ("PYTHONHOME", "PYTHONPATH", "PYTHONEXECUTABLE")


def clean_child_env(base: dict[str, str]) -> dict[str, str]:
    """清理要传给子进程的环境变量。"""
    if not is_frozen():
        return dict(base)
    cleaned: dict[str, str] = {}
    for key, value in base.items():
        if is_dropped_env(key):
            continue
        cleaned[key] = value
    return cleaned


def is_dropped_env(key: str) -> bool:
    """该环境变量是否需要从冻结运行时的子进程环境中剔除。"""
    return is_frozen() and (key in _DROP_EXACT or key.startswith(_DROP_PREFIXES))


def pipeline_command(module: str, argv: Iterable[object] = ()) -> list[str]:
    """构造启动某个分析模块的命令行。"""
    args = [str(item) for item in argv]
    if is_frozen():
        return [executable(), PIPELINE_FLAG, module, *args]
    return [executable(), "-m", module, *args]


def probe_command(python_executable: str | None = None, module_names: Sequence[str] = ()) -> list[str]:
    """构造环境自检命令；``module_names`` 用于分组探测（各自一个子进程）。"""
    if is_frozen():
        return [executable(), PROBE_FLAG, *module_names]
    return [python_executable or executable(), "-m", "genophe3d.core.env_check"]


def is_bundled_command(argv: Sequence[str]) -> bool:
    """判断命令是否已经指向「本程序自己的可执行文件」。

    只有打包运行时才可能为真：源码运行时命令中的解释器应当被用户配置的
    解释器替换（见 :meth:`genophe3d.core.runner.JobRunner._start_current`）。
    """
    if not argv or not is_frozen():
        return False
    return Path(str(argv[0])).name == Path(executable()).name


# ---------------------------------------------------------------------------
# 冻结态下的入口分派
# ---------------------------------------------------------------------------
def ensure_std_streams() -> None:
    """保证标准输出/标准错误可用，而且**能写中文**。

    两件事：

    1. 窗口模式（``console=False``）打包的程序在缺少控制台时 ``sys.stdout`` 可能
       是 ``None``，这里用真实的文件描述符补一个文本流；
    2. 更隐蔽的是**编码**：冻结后的 Windows 产物即使设了
       ``PYTHONIOENCODING=utf-8``，``sys.stdout`` 仍可能是系统代码页（英文 Runner
       上是 cp1252），写中文直接抛 ``UnicodeEncodeError`` —— 这正是 CI 上
       ``--install-data`` 「卡住 1800 秒」的根因：异常在窗口模式里变成 PyInstaller
       的对话框，没人点就永远不退出。macOS / Linux 默认 UTF-8，所以只有 Windows 中招。

    编码策略：输出到管道 / 文件（CI、界面读取子进程输出）统一 **UTF-8**，读取那一侧
    （``env_check``、``verify_bundle.py``、界面的任务日志）本来就是按 UTF-8 解码的；
    输出到真正的控制台则保留用户代码页（GBK 控制台里强制 UTF-8 会变乱码），
    只把错误处理放宽成 ``replace``：宁可显示 ``?``，也不要因为一行中文崩掉。
    """
    for name, fd in (("stdout", 1), ("stderr", 2)):
        stream = getattr(sys, name, None)
        if stream is None:
            try:
                stream = os.fdopen(os.dup(fd), "w", encoding="utf-8", errors="replace", buffering=1)
            except OSError:
                try:
                    stream = open(os.devnull, "w", encoding="utf-8")
                except OSError:  # pragma: no cover - 极端情况
                    continue
            setattr(sys, name, stream)
            continue
        harden_text_stream(stream)


def harden_text_stream(stream: object) -> bool:
    """让一个文本流「写中文不再抛异常、输出不留到最后才冒出来」。

    只改编码与错误处理，不替换流对象本身：pytest、重定向等自己接管 ``sys.stdout``
    的场景不会被这里动到，改不了就保持原样。

    非控制台（管道 / 文件，也就是 CI 与界面读子进程输出）额外打开行缓冲：冻结后的
    程序写管道默认是块缓冲，进程被超时杀掉时缓冲区里的进度会全部丢掉，日志上只剩
    一个「超时」，看不出卡在哪一步。
    """
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is None:  # 不是 TextIOWrapper（例如内存缓冲区）：本来就能写中文
        return False
    try:
        interactive = bool(stream.isatty())  # type: ignore[attr-defined]
    except (AttributeError, ValueError, OSError):
        interactive = False
    try:
        # encoding=None 表示「保持当前编码」（控制台沿用用户代码页）
        reconfigure(
            encoding=None if interactive else "utf-8",
            errors="replace",
            line_buffering=True,
        )
    except (ValueError, OSError, TypeError):  # pragma: no cover - 流已关闭等
        return False
    return True


def dispatch_pipeline(argv: Sequence[str]) -> int:
    """``--run-pipeline <模块名> [参数…]`` 的入口实现。"""
    if not argv:
        print("[ERROR] --run-pipeline 需要模块名", file=sys.stderr)
        return 2
    module_name, rest = argv[0], list(argv[1:])
    ensure_std_streams()
    # 冻结运行时时，模块内部的相对导入依赖包已随程序打包
    if not is_frozen():
        os.environ.setdefault("PYTHONPATH", str(_SOURCE_ROOT))

    import importlib

    sys.argv = [f"{module_name}"] + rest
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:  # noqa: BLE001 - 需要把失败原因直接回传父进程
        print(f"[ERROR] 无法加载分析模块 {module_name}：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    entry = getattr(module, "main", None)
    if not callable(entry):
        print(f"[ERROR] {module_name} 没有 main() 入口", file=sys.stderr)
        return 1
    try:
        entry()
    except SystemExit as exc:  # 分析脚本自行退出
        code = exc.code
        return int(code) if isinstance(code, int) else (0 if code is None else 1)
    except Exception as exc:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        try:
            from genophe3d.pipeline import progress as _progress

            _progress.fail(0, f"{type(exc).__name__}: {exc}")
        except Exception:  # noqa: BLE001 - 连协议都发不出去时仅保留 traceback
            pass
        return 1
    return 0
