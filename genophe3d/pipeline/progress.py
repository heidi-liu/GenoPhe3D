"""分析脚本向界面汇报进度/结果的统一入口。

协议行形如::

    @@GENOPHE3D {"type": "progress", "step": 1, "current": 3, "total": 20}

没有界面时这些行只是普通的标准输出，不影响命令行使用。
"""

from __future__ import annotations

import os
import sys
from typing import Any

try:  # 作为包的一部分运行（python -m genophe3d.pipeline.xxx）
    from genophe3d.core.protocol import encode
except ImportError:  # pragma: no cover - 直接运行脚本时兜底
    _ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from genophe3d.core.protocol import encode


def emit(**payload: Any) -> None:
    """输出一条协议行。"""
    print(encode(payload), flush=True)


def stage(step: int, message: str, **extra: Any) -> None:
    """汇报"当前阶段"（进度不可计算时使用）。"""
    emit(type="progress", step=step, mode="stage", message=message, **extra)


def progress(
    step: int,
    current: float,
    total: float,
    message: str = "",
    **extra: Any,
) -> None:
    """汇报确定性进度。"""
    emit(type="progress", step=step, mode="progress", current=current, total=total, message=message, **extra)


def result(step: int, **fields: Any) -> None:
    """汇报最终结果。"""
    emit(type="result", step=step, **fields)


def fail(step: int, message: str, **extra: Any) -> None:
    """汇报可读的失败原因（脚本仍会以非零状态码退出）。"""
    emit(type="error", step=step, message=message, **extra)


def error_exit(step: int, message: str) -> None:
    """汇报错误并以状态码 1 退出。"""
    fail(step, message)
    sys.exit(f"[ERROR] {message}")
