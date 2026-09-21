"""命令行入口（界面之外的运行模式）。

打包后的程序（``packaging/launcher.py``）与源码运行（``genophe3d.app``）共用这一
份分派逻辑，区别只有一处：前者在**导入 PySide6 之前**先把这些命令处理掉。

这一点在 Windows 上是硬要求。窗口模式（``console=False``）打包出来的程序，
启动阶段一旦抛异常，PyInstaller 会弹一个没人能点的对话框，进程就一直不退出；
而验证脚本只有在子进程结束后才会打印它的输出，于是 CI 上只看得到
「--install-data 超时」，看不到任何原因。``--install-data`` 只是复制文件，
不需要 Qt，也不该因为 Qt 而出问题，所以它必须走这条不碰界面的快路径。

返回约定：:func:`dispatch` 返回退出码；返回 ``None`` 表示「不是命令行模式，
请启动图形界面」。
"""

from __future__ import annotations

import json
import os
import sys
from typing import Callable, Sequence

from .branding import APP_NAME, APP_VERSION
from .core import datastore, runtime

USAGE = f"""{APP_NAME} — MTRN-iPP 桌面分析平台

用法：
  {APP_NAME}                              打开图形界面
  {APP_NAME} --run-pipeline <模块> [参数…]  运行单个分析步骤（供界面调用）
  {APP_NAME} --probe-env                  输出环境自检 JSON
  {APP_NAME} --install-data               只在安装目录里准备内置数据与示例数据
  {APP_NAME} --self-test [输出目录]        离屏渲染界面并自检（打包验证用）
  {APP_NAME} --version                    显示版本

分析模块：
  genophe3d.pipeline.segmentation_yolo    Step 1 图像分割
  genophe3d.pipeline.color_calibration    Step 2 颜色校正
  genophe3d.pipeline.mtrn_resnet          Step 3/4 Multi-ResNet 预测与解释
  genophe3d.pipeline.interpretation_plots Step 4 图件绘制
"""

#: ``--self-test`` 需要 Qt，只能由 ``genophe3d.app`` 注入实现
SelfTest = Callable[[str], int]


def dispatch(argv: Sequence[str], *, self_test: SelfTest | None = None) -> int | None:
    """识别并执行命令行模式；返回退出码，``None`` 表示应当启动图形界面。"""
    runtime.ensure_std_streams()
    arguments = list(argv)
    outcome = _dispatch(arguments, arguments[1:], self_test)
    if outcome is None:
        return None
    code, allow_fast_exit = outcome
    if allow_fast_exit:
        _finish(code)
    return code


def _dispatch(
    arguments: list[str],
    tail: list[str],
    self_test: SelfTest | None,
) -> tuple[int, bool] | None:
    """真正的分派表：返回 ``(退出码, 是否允许直接结束进程)`` 或 ``None``。"""
    if "--version" in tail:
        # 只打印一行：验证脚本取最后一行比对版本号
        print(f"{APP_NAME} {APP_VERSION}", flush=True)
        return 0, True

    if runtime.PIPELINE_FLAG in tail:
        index = arguments.index(runtime.PIPELINE_FLAG)
        # 分析子进程自己会写结果文件与协议行，走正常退出（不快速结束），
        # 免得跳过它自己的收尾逻辑。
        return runtime.dispatch_pipeline(arguments[index + 1 :]), False

    if runtime.PROBE_FLAG in tail:
        from .core import env_check

        runtime.ensure_std_streams()
        print(json.dumps(env_check.collect_report(), ensure_ascii=False), flush=True)
        return 0, True

    if "--self-test" in tail:
        if self_test is None:
            # 离屏自检要建 QApplication：交给界面入口处理
            return None
        index = arguments.index("--self-test")
        rest = arguments[index + 1 :]
        return self_test(rest[0] if rest and not rest[0].startswith("-") else ""), True

    if "--install-data" in tail:
        return _install_data(), True

    if "--help" in tail or "-h" in tail:
        print(USAGE)
        return 0, True

    unknown = [item for item in tail if item.startswith("-")]
    if unknown:
        print(f"未知参数：{' '.join(unknown)}\n\n{USAGE}", file=sys.stderr)
        return 2, True

    return None


def _install_data() -> int:
    """``--install-data``：把母本里的内置数据与示例照片装到数据目录。

    逐项打印进度（安装脚本把它藏在后台，CI 与人工排查则能一眼看出卡在哪一步）。
    """
    root = datastore.data_root()
    print(f"==> 安装内置数据与示例照片：{root}", flush=True)
    report = datastore.ensure_data(progress=lambda message: print(f"    {message}", flush=True))
    print(f"{APP_NAME} 数据目录：{root}（{report.summary()}）", flush=True)
    for message in report.errors[:5]:
        print(f"[错误] {message}", file=sys.stderr, flush=True)
    return 0 if report.ok else 1


def _finish(code: int) -> None:
    """冻结运行时的退出兜底：命令行工作做完就直接结束进程。

    窗口模式的程序退出时要清理 Qt / OpenMP / 后台线程，这些收尾在 Windows 上
    偶尔会卡住不返回，CI 里表现为「结果早就打印完了，进程却一直不退」。
    命令行模式下工作已经结束，最稳的做法是刷出输出后直接结束进程。
    排查问题时可以设 ``GENOPHE3D_NO_FAST_EXIT=1`` 关掉这个行为。
    """
    if not runtime.is_frozen() or os.environ.get("GENOPHE3D_NO_FAST_EXIT"):
        return
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None:
                stream.flush()
        except (OSError, ValueError):  # pragma: no cover - 流已经不可写时忽略
            pass
    os._exit(code)
