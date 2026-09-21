"""命令行入口（界面之外的运行模式）。

``packaging/launcher.py``（打包后）和 ``genophe3d.app``（源码运行）共用这一张分派表。
打包入口会在导入 PySide6 **之前**先问这里一次，于是 ``--version`` / ``--probe-env``
/ ``--install-data`` / ``--help`` 都不碰 Qt：分析子进程不必为 Qt 付启动开销，
``--install-data`` 这种纯复制文件的操作也不会因为 Qt 而失败。

:func:`dispatch` 返回退出码；返回 ``None`` 表示「不是命令行模式，请启动界面」。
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

#: ``--self-test`` 需要 QApplication，只能由 ``genophe3d.app`` 注入实现
SelfTest = Callable[[str], int]


def dispatch(argv: Sequence[str], *, self_test: SelfTest | None = None) -> int | None:
    """执行命令行模式；返回退出码，``None`` 表示应当启动图形界面。"""
    runtime.ensure_std_streams()
    arguments = list(argv)
    tail = arguments[1:]

    def finish(code: int, *, fast: bool = True) -> int:
        """统一出口：冻结运行时刷出输出后直接结束进程。

        窗口模式的程序退出时要清理 Qt / OpenMP / 后台线程，这些收尾偶尔会卡住不返回，
        CI 里表现为「结果早就打印完了，进程却一直不退」。命令行模式下工作已经结束，
        直接结束进程最稳；排查时可以设 ``GENOPHE3D_NO_FAST_EXIT=1`` 关掉这个行为。
        分析子进程（``--run-pipeline``）传 ``fast=False``：它有自己的收尾逻辑。
        """
        if fast and runtime.is_frozen() and not os.environ.get("GENOPHE3D_NO_FAST_EXIT"):
            for stream in (sys.stdout, sys.stderr):
                try:
                    if stream is not None:
                        stream.flush()
                except (OSError, ValueError):  # pragma: no cover - 流已不可写
                    pass
            os._exit(code)
        return code

    if "--version" in tail:
        # 只打印一行：验证脚本取最后一行比对版本号
        print(f"{APP_NAME} {APP_VERSION}", flush=True)
        return finish(0)

    if runtime.PIPELINE_FLAG in tail:
        index = arguments.index(runtime.PIPELINE_FLAG)
        return finish(runtime.dispatch_pipeline(arguments[index + 1 :]), fast=False)

    if runtime.PROBE_FLAG in tail:
        from .core import env_check

        # --probe-env 后面可以带模块名（界面按组探测，每个子进程只加载一类框架，
        # 否则 macOS 上 torch 与 TensorFlow 的 OpenMP 运行时会互相打架）；
        # 不带名字表示探测全部（CI 直接调用时就是这样）。
        index = arguments.index(runtime.PROBE_FLAG)
        names = [item for item in arguments[index + 1 :] if not item.startswith("-")]
        print(json.dumps(env_check.collect_report(names or None), ensure_ascii=False), flush=True)
        return finish(0)

    if "--self-test" in tail:
        if self_test is None:
            return None  # 离屏自检要建 QApplication：交给界面入口处理
        index = arguments.index("--self-test")
        rest = arguments[index + 1 :]
        return finish(self_test(rest[0] if rest and not rest[0].startswith("-") else ""))

    if "--install-data" in tail:
        return finish(install_data())

    if "--help" in tail or "-h" in tail:
        print(USAGE, flush=True)
        return finish(0)

    unknown = [item for item in tail if item.startswith("-")]
    if unknown:
        print(f"未知参数：{' '.join(unknown)}\n\n{USAGE}", file=sys.stderr, flush=True)
        return finish(2)

    return None


def install_data() -> int:
    """``--install-data``：把母本里的内置数据与示例照片装到数据目录。

    逐项打印进度：安装脚本把它藏在后台，CI 与人工排查则能一眼看出卡在哪一步。
    """
    root = datastore.data_root()
    print(f"==> 安装内置数据与示例照片：{root}", flush=True)
    report = datastore.ensure_data(progress=lambda message: print(f"    {message}", flush=True))
    print(f"{APP_NAME} 数据目录：{root}（{report.summary()}）", flush=True)
    for message in report.errors[:5]:
        print(f"[错误] {message}", file=sys.stderr, flush=True)
    return 0 if report.ok else 1
