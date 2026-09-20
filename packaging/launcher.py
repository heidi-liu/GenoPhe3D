"""PyInstaller 打包入口。

打包后的程序同时承担两种角色：

* 不带参数启动 → 打开图形界面；
* 带 ``--run-pipeline <模块>`` → 作为分析子进程运行某一步分析。

这里在导入 PySide6 之前先处理分析子进程分支，避免每一步分析都为 Qt 付出启动开销。
"""

from __future__ import annotations

import multiprocessing
import sys


def _run() -> int:
    argv = sys.argv
    fast_flags = {"--run-pipeline", "--probe-env", "--version"}
    if any(flag in argv[1:] for flag in fast_flags):
        from genophe3d.core import runtime

        if runtime.PIPELINE_FLAG in argv[1:]:
            index = argv.index(runtime.PIPELINE_FLAG)
            return runtime.dispatch_pipeline(argv[index + 1 :])
        if runtime.PROBE_FLAG in argv[1:]:
            import json

            from genophe3d.core import env_check

            runtime.ensure_std_streams()
            index = argv.index(runtime.PROBE_FLAG)
            names = [item for item in argv[index + 1 :] if not item.startswith("-")]
            print(
                json.dumps(env_check.collect_report(names or None), ensure_ascii=False),
                flush=True,
            )
            return 0
        from genophe3d.branding import APP_NAME, APP_VERSION

        # --version 在窗口模式（Windows console=False）下同样需要保证 stdout 可用
        runtime.ensure_std_streams()
        print(f"{APP_NAME} {APP_VERSION}")
        return 0

    from genophe3d.app import main

    return main()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(_run())
