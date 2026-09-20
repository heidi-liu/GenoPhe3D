"""界面与分析子进程之间的通信协议。

分析脚本（``genophe3d.pipeline.*``）在标准输出中插入结构化行::

    @@GENOPHE3D {"type": "progress", "step": 1, "current": 3, "total": 20, "message": "..."}
    @@GENOPHE3D {"type": "result",   "step": 1, "outputs": {...}}

其余输出行按普通日志处理。协议行使用固定前缀，解析失败时不会影响日志展示。
"""

from __future__ import annotations

import json
from typing import Any, Iterable

PREFIX = "@@GENOPHE3D"


def encode(payload: dict[str, Any]) -> str:
    """编码为协议行（不含结尾换行）。"""
    return f"{PREFIX} {json.dumps(payload, ensure_ascii=False, default=str)}"


def decode(line: str) -> dict[str, Any] | None:
    """解析协议行；普通日志行返回 ``None``。"""
    if not line:
        return None
    text = line.lstrip()
    if not text.startswith(PREFIX):
        return None
    body = text[len(PREFIX) :].strip()
    if not body:
        return None
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def split_lines(buffer: str) -> tuple[list[str], str]:
    """把流式文本切分为完整行与剩余缓冲。"""
    if "\n" not in buffer:
        return [], buffer
    parts = buffer.split("\n")
    return parts[:-1], parts[-1]


def iter_decoded(lines: Iterable[str]) -> Iterable[tuple[str, dict[str, Any] | None]]:
    for line in lines:
        yield line, decode(line)
