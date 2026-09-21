"""PyInstaller 打包入口。

打包后的程序同时承担两种角色：

* 不带参数启动 → 打开图形界面；
* 带 ``--run-pipeline`` / ``--version`` / ``--probe-env`` / ``--install-data`` /
  ``--help`` → 命令行模式（分派表在 ``genophe3d/cli.py``）。

命令行模式在导入 PySide6 **之前**就处理掉：分析子进程不必为 Qt 付启动开销，
``--install-data`` 这种纯粹复制文件的活儿也不会因为 Qt 而失败（Windows 窗口模式下
Qt 的问题会让进程卡住不退出，CI 上只能看到一个超时）。

最后一道保险是 :func:`_main`：漏出来的异常写进日志并以非零码退出，绝不留给
bootloader 去弹一个没人能点的对话框（``windows.spec`` 里已关掉那个对话框）。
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


def _report_fatal(text: str) -> None:
    """把异常写进还能写的标准流；Windows 上再弹一个原生对话框。

    CI 里（``CI=true``，GitHub Actions 自己会设）只写日志、绝不弹窗：窗口模式的
    程序弹了没人点的对话框，进程就会一直挂到超时。``GENOPHE3D_NO_DIALOG=1``
    也可以显式关掉弹窗。
    """
    for name in ("stderr", "stdout"):
        stream = getattr(sys, name, None)
        if stream is None:
            continue
        try:
            stream.write(text)
            stream.flush()
            break
        except (OSError, ValueError):  # pragma: no cover - 流不可写时换下一个
            continue

    if os.name != "nt" or os.environ.get("CI") or os.environ.get("GENOPHE3D_NO_DIALOG"):
        return
    try:
        import ctypes

        from genophe3d.branding import APP_NAME

        tail = "\n".join(text.strip().splitlines()[-12:])[:1800]
        ctypes.windll.user32.MessageBoxW(  # type: ignore[attr-defined]
            None, tail, f"{APP_NAME} 启动失败", 0x10
        )
    except Exception:  # noqa: BLE001 - 弹窗失败不影响日志与退出码
        pass


def _main() -> int:
    try:
        return _run()
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001 - 打包后没有控制台，原因必须自己留下来
        text = traceback.format_exc()
        try:
            from genophe3d.core import runtime

            runtime.ensure_std_streams()
        except BaseException:  # noqa: BLE001 - 连补流都失败时也要继续写日志
            pass
        _report_fatal(text)
        return 1


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(_main())
