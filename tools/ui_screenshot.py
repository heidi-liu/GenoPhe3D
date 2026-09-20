#!/usr/bin/env python3
"""离屏渲染界面截图，用于开发期视觉检查。

用法::

    QT_QPA_PLATFORM=offscreen python tools/ui_screenshot.py out_dir

脚本会先建一个临时项目（首页 + 四步页面需要有项目才显示路径），等环境自检完成后
再截图，并在结束时正常关闭窗口，避免遗留探测线程。
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QElapsedTimer, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from genophe3d.app import app_icon  # noqa: E402
from genophe3d.core.settings import Settings  # noqa: E402
from genophe3d.i18n import set_language  # noqa: E402
from genophe3d.ui.main_window import MainWindow  # noqa: E402
from genophe3d.ui.pages.settings_dialog import SettingsDialog  # noqa: E402
from genophe3d.ui.theme import apply_theme  # noqa: E402


def main() -> int:
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/genophe3d-ui").expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("GENOPHE3D_HOME", str(out_dir / "config"))

    app = QApplication(sys.argv[:1])
    app.setWindowIcon(app_icon())
    apply_theme(app)
    # 与 app.main 一致：语言在创建窗口之前生效
    set_language(Settings.load().language)
    window = MainWindow()
    window.resize(1400, 940)
    window.show()
    app.processEvents()

    work = Path(tempfile.mkdtemp(prefix="genophe3d-screenshot-"))
    ok, message = window.apply_project("ScreenshotProject", str(work))
    if not ok:
        print(f"无法创建截图项目：{message}")
        return 1
    app.processEvents()

    # 等待后台环境自检完成（首次导入 torch/tensorflow 可能需要十几秒）
    timer = QElapsedTimer()
    timer.start()
    while window.environment is None and timer.elapsed() < 180_000:
        app.processEvents()

    for index, name in ((0, "home"), (1, "step1"), (2, "step2"), (3, "step3"), (4, "step4")):
        window.go_to_page(index)
        for _ in range(3):
            app.processEvents()
        target = out_dir / f"{name}.png"
        window.grab().save(str(target))
        print(f"saved {target}")

    def _grab_settings() -> None:
        for widget in app.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.grab().save(str(out_dir / "settings.png"))
                print(f"saved {out_dir / 'settings.png'}")
                widget.close()

    QTimer.singleShot(600, _grab_settings)
    window.open_settings()

    window.close()
    app.processEvents()
    shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
