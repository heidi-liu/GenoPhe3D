"""PyInstaller 打包入口。

打包后的程序同时承担两种角色：

* 不带参数启动 → 打开图形界面；
* 带 ``--run-pipeline <模块>`` / ``--version`` / ``--probe-env`` /
  ``--install-data`` / ``--help`` → 命令行模式（分派表在 ``genophe3d/cli.py``）。

这里在导入 PySide6 **之前**先把命令行模式处理掉，原因有两个：

1. 每一步分析都不必为 Qt 付启动开销；
2. **Windows 窗口模式（``console=False``）** 下，Qt 的导入或退出清理一旦出问题，
   进程会卡住不退出（PyInstaller 还会弹一个没人能点的错误对话框），CI 上只能看到
   「``--install-data`` 超时」而看不到任何原因。``--install-data`` 只是复制文件，
   走这条不碰 Qt 的路径就没有这个风险。

最后一道保险是 :func:`_main`：任何漏出来的异常都会被写进日志并以非零码退出，
而不是变成一个没人能点的对话框。
"""

from __future__ import annotations

import multiprocessing
import os
import sys
import traceback


def _run() -> int:
    from genophe3d.cli import dispatch

    # 返回 None 表示「不是命令行模式」：这时才付出 Qt 的启动开销
    code = dispatch(sys.argv)
    if code is not None:
        return code

    from genophe3d.app import main

    return main()


def _write_traceback(text: str) -> None:
    """把异常写到还能写的标准流上（窗口模式下 stderr 可能是 None）。"""
    for name in ("stderr", "stdout"):
        stream = getattr(sys, name, None)
        if stream is None:
            continue
        try:
            stream.write(text)
            stream.flush()
            return
        except (OSError, ValueError):  # pragma: no cover - 流不可写时换下一个
            continue


def _show_fatal_dialog(text: str) -> None:
    """Windows 下再弹一个原生对话框：用户双击运行时至少知道启动失败了。

    CI 与无界面环境里绝不弹窗（``CI=true`` 由 GitHub Actions 自己设置）：窗口模式
    打包的程序一旦弹出没人能点的对话框，进程就会一直卡在那里，CI 上表现为超时
    而不是失败。``GENOPHE3D_NO_DIALOG=1`` 也可以显式关掉。
    """
    if os.name != "nt" or os.environ.get("CI") or os.environ.get("GENOPHE3D_NO_DIALOG"):
        return
    try:
        import ctypes

        from genophe3d.branding import APP_NAME

        tail = "\n".join(text.strip().splitlines()[-12:])[:1800]
        ctypes.windll.user32.MessageBoxW(  # type: ignore[attr-defined]
            None, tail, f"{APP_NAME} 启动失败", 0x10
        )
    except Exception:  # noqa: BLE001 - 弹窗失败不影响已经写下的日志与退出码
        pass


def _main() -> int:
    """顶层兜底：异常写日志 + 非零退出，绝不留给 bootloader 去弹窗等待。"""
    try:
        return _run()
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001 - 打包后没有控制台，必须自己把原因留下来
        text = traceback.format_exc()
        try:
            from genophe3d.core import runtime

            runtime.ensure_std_streams()
        except BaseException:  # noqa: BLE001 - 连补流都失败时也要继续写日志
            pass
        _write_traceback(text)
        _show_fatal_dialog(text)
        return 1


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(_main())
