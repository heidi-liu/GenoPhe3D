"""分析任务的子进程调度器。

每一步分析都在**独立进程**中运行：

* 深度学习框架崩溃、内存溢出不会带走界面；
* 源码运行时子进程执行 ``python -m genophe3d.pipeline.xxx``，沿用 conda 环境中的依赖；
* 打包（PyInstaller）运行时时子进程重新启动应用程序本身并附带
  ``--run-pipeline genophe3d.pipeline.xxx``（见 :mod:`genophe3d.core.runtime`）；
* 标准输出按行解析：协议行转成进度/结果信号，其余内容进入日志面板。
"""

from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from PySide6.QtCore import (
    QObject,
    QProcess,
    QProcessEnvironment,
    QTimer,
    Signal,
)

from . import protocol, runtime


@dataclass
class Command:
    """一次子进程调用。"""

    argv: list[str]
    label: str = ""
    cwd: str | None = None
    optional: bool = False
    """optional=True 时失败不中断整个序列（例如可选的评估/绘图）。"""

    def display(self) -> str:
        return " ".join(shlex.quote(part) for part in self.argv)


@dataclass
class JobOutcome:
    label: str
    exit_code: int
    ok: bool
    results: list[dict] = field(default_factory=list)


class JobRunner(QObject):
    """把一串 :class:`Command` 顺序交给子进程执行，并向界面汇报状态。"""

    sequence_started = Signal(int)              # 命令总数
    command_started = Signal(str, str)          # label, 命令行
    log_line = Signal(str)                      # 原始输出行
    progress = Signal(dict)                     # 协议 progress
    result = Signal(dict)                       # 协议 result
    command_finished = Signal(str, int)         # label, exit code
    finished = Signal(bool, str)                # 是否全部成功, 概要信息

    KILL_DELAY_MS = 5000

    def __init__(self, python_executable: str, app_root: Path, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._python = python_executable
        self._app_root = Path(app_root)
        self._commands: list[Command] = []
        self._index = 0
        self._buffer_out = ""
        self._buffer_err = ""
        self._cancel_requested = False
        self._outcomes: list[JobOutcome] = []
        self._current_results: list[dict] = []

        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.SeparateChannels)
        self._process.readyReadStandardOutput.connect(self._read_stdout)
        self._process.readyReadStandardError.connect(self._read_stderr)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)

        self._kill_timer = QTimer(self)
        self._kill_timer.setSingleShot(True)
        self._kill_timer.timeout.connect(self._force_kill)

    # ------------------------------------------------------------------
    @property
    def is_running(self) -> bool:
        return self._process.state() != QProcess.NotRunning

    @property
    def outcomes(self) -> list[JobOutcome]:
        return list(self._outcomes)

    def set_workspace(self, path: str | Path) -> None:
        """更换工作目录（切换项目时调用）。"""
        self._app_root = Path(path)

    def run(self, commands: Sequence[Command], extra_env: dict[str, str] | None = None) -> None:
        if self.is_running:
            raise RuntimeError("已有任务在运行")
        self._commands = list(commands)
        if not self._commands:
            raise ValueError("没有可执行的命令")
        self._index = 0
        self._cancel_requested = False
        self._outcomes = []
        self._extra_env = dict(extra_env or {})
        self.sequence_started.emit(len(self._commands))
        self._start_current()

    def cancel(self) -> None:
        if not self.is_running:
            return
        self._cancel_requested = True
        self.log_line.emit("[界面] 已请求取消，正在结束当前进程…")
        self._process.terminate()
        self._kill_timer.start(self.KILL_DELAY_MS)

    # ------------------------------------------------------------------
    def _environment(self) -> QProcessEnvironment:
        env = QProcessEnvironment.systemEnvironment()
        if runtime.is_frozen():
            # 去掉父进程从 bootloader 继承的 DYLD_* 等变量，避免子进程重复加载
            # 动态库（macOS 上会让 OpenMP 运行时初始化两次而随机崩溃）
            for key in env.keys():
                if runtime.is_dropped_env(key):
                    env.remove(key)
        # 与环境自检使用同一套子进程环境（OpenMP 兼容、无界面绘图、YOLO 配置目录等）
        for key, value in runtime.child_env({"GENOPHE3D_APP_ROOT": str(self._app_root)}).items():
            env.insert(key, value)

        if not runtime.is_frozen():
            # 源码运行时导入的是仓库里的 genophe3d，而不是项目目录
            pythonpath = [str(runtime.bundle_dir())]
            existing = env.value("PYTHONPATH")
            if existing:
                pythonpath.append(existing)
            env.insert("PYTHONPATH", os.pathsep.join(pythonpath))

        for key, value in self._extra_env.items():
            env.insert(key, str(value))
        return env

    def _start_current(self) -> None:
        command = self._commands[self._index]
        argv = list(command.argv)
        if argv and not runtime.is_bundled_command(argv):
            # 源码运行：统一使用用户配置的解释器；打包运行时时命令本就指向应用程序本身
            argv[0] = self._python
        program = argv[0]
        args = argv[1:]

        self._buffer_out = ""
        self._buffer_err = ""
        self._current_results = []
        self._process.setProgram(program)
        self._process.setArguments(args)
        self._process.setProcessEnvironment(self._environment())
        cwd = command.cwd or str(self._app_root)
        self._process.setWorkingDirectory(cwd)

        label = command.label or f"命令 {self._index + 1}/{len(self._commands)}"
        self.command_started.emit(label, command.display())
        self.log_line.emit(f"$ {command.display()}")
        self._process.start()

    # ------------------------------------------------------------------
    def _read_stdout(self) -> None:
        text = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._buffer_out += text
        lines, self._buffer_out = protocol.split_lines(self._buffer_out)
        for line in lines:
            self._handle_line(line)

    def _read_stderr(self) -> None:
        text = bytes(self._process.readAllStandardError()).decode("utf-8", errors="replace")
        self._buffer_err += text
        lines, self._buffer_err = protocol.split_lines(self._buffer_err)
        for line in lines:
            stripped = line.rstrip()
            if stripped:
                self.log_line.emit(stripped)

    def _handle_line(self, line: str) -> None:
        payload = protocol.decode(line)
        if payload is None:
            if line.strip():
                self.log_line.emit(line.rstrip())
            return
        kind = payload.get("type")
        if kind == "progress":
            self.progress.emit(payload)
        elif kind == "result":
            self._current_results.append(payload)
            self.result.emit(payload)
        else:
            self.log_line.emit(line.rstrip())

    # ------------------------------------------------------------------
    def _flush_buffers(self) -> None:
        for buffer in (self._buffer_out, self._buffer_err):
            tail = buffer.strip()
            if tail:
                for line in tail.splitlines():
                    self._handle_line(line)
        self._buffer_out = ""
        self._buffer_err = ""

    def _on_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self._kill_timer.stop()
        self._flush_buffers()
        command = self._commands[self._index]
        ok = exit_code == 0 and not self._cancel_requested
        self._outcomes.append(
            JobOutcome(command.label or f"命令 {self._index + 1}", exit_code, ok, list(self._current_results))
        )
        self.command_finished.emit(command.label or "", exit_code)

        if self._cancel_requested:
            self.log_line.emit("[界面] 任务已取消。")
            self.finished.emit(False, "已取消")
            return

        if exit_code != 0:
            if command.optional:
                self.log_line.emit(f"[界面] 可选步骤失败（退出码 {exit_code}），继续后续步骤。")
            else:
                self.log_line.emit(f"[界面] 步骤失败，退出码 {exit_code}。")
                self.finished.emit(False, f"{command.label or '分析'} 失败（退出码 {exit_code}）")
                return

        self._index += 1
        if self._index >= len(self._commands):
            self.finished.emit(True, "全部步骤完成")
            return
        self._start_current()

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.FailedToStart:
            program = self._process.program()
            hint = ""
            try:
                missing = not Path(program).exists()
            except OSError:
                missing = False
            if missing:
                # 常见于「程序正在被覆盖安装 / 被移动或删除」时点了运行
                hint = "：程序文件不存在（可能正在安装、被移动或删除，请装好后再试）"
            self.log_line.emit(f"[界面] 无法启动分析子进程：{program}{hint}")
            self.finished.emit(
                False,
                f"无法启动分析子进程：{program}{hint}"
                if missing
                else "无法启动分析子进程，请检查程序是否完整、解释器路径是否正确。",
            )

    def _force_kill(self) -> None:
        if self.is_running:
            self.log_line.emit("[界面] 强制结束进程。")
            self._process.kill()


def python_module_command(module: str, argv: Iterable[str]) -> list[str]:
    """构造运行某个分析模块的命令（源码运行 / 打包运行自动适配）。"""
    return runtime.pipeline_command(module, argv)
