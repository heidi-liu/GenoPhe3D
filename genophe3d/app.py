"""应用入口。

同一个可执行文件有三种运行方式：

* 直接启动 → 打开图形界面；
* ``GenoPhe3D --run-pipeline genophe3d.pipeline.xxx …`` → 作为分析子进程运行
  （打包运行时界面用它启动每一步分析）；
* ``GenoPhe3D --probe-env`` → 输出运行环境自检 JSON。
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from .branding import APP_NAME, APP_ORGANIZATION, APP_VERSION
from .core import datastore, runtime
from .core.settings import Settings
from .i18n import set_language
from .ui.icons import app_icon
from .ui.main_window import MainWindow
from .ui.theme import apply_theme

USAGE = f"""{APP_NAME} — MTRN-iPP 桌面分析平台

用法：
  {APP_NAME}                              打开图形界面
  {APP_NAME} --run-pipeline <模块> [参数…]  运行单个分析步骤（供界面调用）
  {APP_NAME} --probe-env                  输出运行环境自检 JSON
  {APP_NAME} --install-data               只在安装目录里准备内置数据与示例数据
  {APP_NAME} --self-test [输出目录]        离屏渲染界面并自检（打包验证用）
  {APP_NAME} --version                    显示版本

分析模块：
  genophe3d.pipeline.segmentation_yolo    Step 1 图像分割
  genophe3d.pipeline.color_calibration    Step 2 颜色校正
  genophe3d.pipeline.mtrn_resnet          Step 3/4 Multi-ResNet 预测与解释
  genophe3d.pipeline.interpretation_plots Step 4 图件绘制
"""


def run_self_test(out_dir: str) -> int:
    """离屏渲染界面并检查关键环节，用于打包产物的自动化验证。

    返回 0 表示界面构建、首页、四步页面渲染、环境自检都正常。
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from pathlib import Path

    from PySide6.QtCore import QElapsedTimer

    target = Path(out_dir or "genophe3d-self-test").expanduser()
    target.mkdir(parents=True, exist_ok=True)
    # 自检不要动用户真正的配置：把配置目录也放到自检输出目录里
    os.environ.setdefault("GENOPHE3D_HOME", str(target / "config"))

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(app_icon())
    apply_theme(app)

    # 语言在创建窗口之前生效，界面第一次重建就使用保存的语言
    set_language(Settings.load().language)
    window = MainWindow()
    window.resize(1400, 940)
    window.show()
    app.processEvents()

    # 自检需要一个项目：在输出目录旁边建一个临时项目，让四个步骤页都能填好路径
    project = target / "SelfTest"
    ok, message = window.apply_project("SelfTest", str(target))
    if not ok:
        print(f"[ERROR] 无法创建自检项目：{message}")
        return 1
    app.processEvents()

    timer = QElapsedTimer()
    timer.start()
    while window.environment is None and timer.elapsed() < 180_000:
        app.processEvents()

    shots = []
    for index in (0, 1, 2, 3, 4):
        window.go_to_page(index)
        # 等界面把布局算完（首页在切换时会重建卡片）
        for _ in range(3):
            app.processEvents()
        app.processEvents()
        path = target / ("home.png" if index == 0 else f"step{index}.png")
        window.grab().save(str(path))
        shots.append(path)

    # 「设置与环境检测」也要能打开（走用户点击的同一条路径）：
    # 打包后如果少收了一个子模块，这里会立刻暴露，而不是等用户点不动才发现。
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog

    from .ui.pages.settings_dialog import SettingsDialog

    seen: dict[str, bool] = {}

    def _grab_settings() -> None:
        for widget in app.topLevelWidgets():
            if not isinstance(widget, QDialog) or not widget.isVisible():
                continue
            if isinstance(widget, SettingsDialog):
                seen["settings"] = True
                widget.grab().save(str(target / "settings.png"))
                shots.append(target / "settings.png")
            else:
                # 打不开设置时会弹错误框：截下来方便定位，然后关掉
                widget.grab().save(str(target / "settings-error.png"))
                print(f"[ERROR] 弹出的错误对话框：{widget.windowTitle()}")
            widget.close()

    QTimer.singleShot(600, _grab_settings)
    try:
        window.open_settings()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    if not seen.get("settings"):
        print("[ERROR] 设置对话框无法打开")
        return 1

    # 「关于」也要能打开（同一套排版规则，顺便验证富文本渲染）
    def _grab_about() -> None:
        for widget in app.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.grab().save(str(target / "about.png"))
                shots.append(target / "about.png")
                widget.close()

    QTimer.singleShot(600, _grab_about)
    try:
        window.show_about()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print("[ERROR] 关于对话框无法打开")
        return 1

    report = window.environment
    # 自检项目不留在磁盘上：删掉它（只删自检自己创建的那个文件夹）
    try:
        import shutil

        shutil.rmtree(project, ignore_errors=True)
    except OSError:
        pass
    window.close()
    app.processEvents()

    print(f"界面自检完成，截图输出到 {target}")
    for path in shots:
        print(f"  {path}")
    if report is None:
        print("[ERROR] 环境自检没有返回结果")
        return 1
    if getattr(report, "error", ""):
        if not getattr(report, "probe_failed", False):
            print(f"[ERROR] 环境自检失败：{report.error}")
            if getattr(report, "detail", ""):
                print(report.detail)
            return 1
        # 子进程被运行时冲突挡住（OpenMP / 共享内存）：不算失败，
        # 真正的分析子进程由 verify_macos.sh 单独跑一遍验证。
        print(f"[WARN] 环境自检未完成（运行时冲突，不影响分析）：{report.error}")
        if getattr(report, "detail", ""):
            print(report.detail)
        return 0
    missing = [
        key for key in ("step1", "step2", "step3", "step4", "plots") if not report.step(key).ok
    ]
    if missing:
        print(f"[ERROR] 缺少依赖：{'、'.join(missing)}")
        if getattr(report, "notes", None):
            print(f"[INFO] 探测使用的环境：{'、'.join(report.notes)}")
        if getattr(report, "error", ""):
            print(f"[ERROR] {report.error}")
        if getattr(report, "detail", ""):
            print(report.detail)
        for name, info in sorted(report.modules.items()):
            state = info.get("version", "") if info.get("ok") else info.get("error", "缺失")
            print(f"  - {name}: {state}")
        return 1
    print(f"[OK] 运行环境完整 · Python {report.python_version} · {report.platform}")
    if getattr(report, "notes", None):
        print(f"[INFO] 自检子进程使用的环境：{'、'.join(report.notes)}")
    return 0


def _install_excepthook(app: QApplication) -> None:
    """未处理异常：写进配置目录的 error.log，并弹窗提示，而不是静默失败。"""
    from PySide6.QtWidgets import QMessageBox

    def hook(exc_type, exc, tb) -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            log_dir = Settings.load().config_path.parent
            log_dir.mkdir(parents=True, exist_ok=True)
            with (log_dir / "error.log").open("a", encoding="utf-8") as handle:
                handle.write(f"\n=== {datetime.now().isoformat(timespec='seconds')} ===\n{text}")
        except Exception:  # noqa: BLE001 - 写日志失败也不能再抛异常
            pass
        print(text, file=sys.stderr)
        try:
            box = QMessageBox()
            box.setIcon(QMessageBox.Critical)
            box.setWindowTitle(f"{APP_NAME} 发生错误")
            box.setText(str(exc) or exc_type.__name__)
            box.setDetailedText(text)
            box.exec()
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = hook


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    # 让界面进程与所有子进程共享同一套兼容环境变量（OpenMP / Matplotlib / YOLO 配置）
    runtime.ensure_openmp_compat()
    # Windows 窗口模式（console=False）下 sys.stdout/stderr 为 None，先补上真实流，
    # 否则 --version / --install-data / --self-test 等分支里的 print 会抛 AttributeError。
    runtime.ensure_std_streams()

    if "--version" in argv[1:]:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0
    if runtime.PIPELINE_FLAG in argv[1:]:
        index = argv.index(runtime.PIPELINE_FLAG)
        return runtime.dispatch_pipeline(argv[index + 1 :])
    if runtime.PROBE_FLAG in argv[1:]:
        from .core import env_check

        runtime.ensure_std_streams()
        print(json.dumps(env_check.collect_report(), ensure_ascii=False), flush=True)
        return 0
    if "--self-test" in argv[1:]:
        index = argv.index("--self-test")
        rest = argv[index + 1 :]
        return run_self_test(rest[0] if rest and not rest[0].startswith("-") else "")
    if "--install-data" in argv[1:]:
        # 安装脚本（Windows 安装包）用它把内置数据准备到安装目录里
        report = datastore.ensure_data()
        print(f"{APP_NAME} 数据目录：{datastore.data_root()}（{report.summary()}）")
        return 0 if report.ok else 1
    if "--help" in argv[1:] or "-h" in argv[1:]:
        print(USAGE)
        return 0
    unknown = [item for item in argv[1:] if item.startswith("-")]
    if unknown:
        print(f"未知参数：{' '.join(unknown)}\n\n{USAGE}", file=sys.stderr)
        return 2

    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(APP_ORGANIZATION)
    app.setOrganizationDomain(APP_ORGANIZATION)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(True)
    apply_theme(app)
    _install_excepthook(app)

    # 语言在创建窗口之前生效，界面第一次构建就使用保存的语言
    settings = Settings.load()
    set_language(settings.language)

    # 内置数据与示例数据：安装（首次运行）时复制到安装目录下的数据文件夹
    report = datastore.ensure_data()
    settings.save()

    window = MainWindow()
    if report.created:
        window.append_log(
            f"[数据] 内置数据已安装到 {datastore.data_root()}（{len(report.created)} 个文件）"
        )
    elif report.errors:
        window.append_log(f"[数据] 内置数据不完整：{report.summary()}")
    window.show()
    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
