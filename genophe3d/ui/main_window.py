"""主窗口：菜单、导航、页面栈、任务栏、日志面板与环境检测。"""

from __future__ import annotations

from pathlib import Path
from threading import Thread

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..branding import (
    APP_NAME,
    APP_NAME_CN,
    APP_VERSION,
    PIPELINE_NAME,
    STEP_ICONS,
    WINDOW_DEFAULT_SIZE,
    WINDOW_MIN_SIZE,
)
from ..core import datastore, env_check, runtime
from ..core.runner import Command, JobRunner
from ..core.settings import Settings
from ..core.utils import executable_python, open_with_default_app, reveal_in_file_manager
from ..i18n import current_language, en, is_english, set_language, tr, tr_join
from .components import LogView, PanelIsland, ghost_button, hbox, secondary_button
from .icons import app_icon_pixmap, icon
from .sidebar import Sidebar
from .pages.documentation import DocumentationPage
from .theme import COLORS


class EnvironmentProbe(QObject):
    """在后台线程中探测分析环境。"""

    finished = Signal(object)

    def __init__(self, python_executable: str) -> None:
        super().__init__()
        self._python = python_executable

    def run(self) -> None:
        report = env_check.probe(self._python)
        self.finished.emit(report)


def _about_row(title: str, value: str) -> str:
    """「关于」对话框里的一行：中文标题 + 英文小字，值是普通文本。

    英文界面下只有英文（与界面其它位置保持同一套排版规则）。
    """
    label = tr(title)
    hint = en(title)
    if hint and not is_english():
        label = f"{label}<br><span style='color:#6b8f96; font-size:10px;'>{hint}</span>"
    return (
        "<tr>"
        "<td width='118' style='padding:4px 16px 4px 0; vertical-align:top; color:#0B4753;'>"
        f"<b>{label}</b></td>"
        f"<td style='padding:4px 0; vertical-align:top;'>{value}</td>"
        "</tr>"
    )


class MainWindow(QMainWindow):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # 内置数据与示例数据：安装时（或首次运行）复制到安装目录下的数据文件夹
        self.data_report = datastore.ensure_data()
        self.settings = Settings.load()
        self.settings.resolve_interpreter()

        self._update_title()
        self.setMinimumSize(*WINDOW_MIN_SIZE)
        self.resize(*WINDOW_DEFAULT_SIZE)

        self.runner = JobRunner(self.settings.python_executable or executable_python(),
                                self.project_root(), self)
        self.runner.log_line.connect(self.append_log)
        self.runner.progress.connect(self._on_progress)
        self.runner.result.connect(self._on_result)
        self.runner.finished.connect(self._on_job_finished)
        self.runner.command_started.connect(self._on_command_started)

        self.completed_steps: set[int] = set()
        self.environment: env_check.EnvironmentReport | None = None
        self._active_page = None

        self._build_ui()
        self._build_menus()
        if self.data_report.errors:
            self.append_log(
                tr("[数据] 内置数据不完整：{detail}").format(detail=self.data_report.summary())
            )
        self._start_environment_probe()
        self.restore_geometry()

    # ------------------------------------------------------------------
    # 界面构建
    # ------------------------------------------------------------------
    def _update_title(self) -> None:
        middle = "" if is_english() else f" · {APP_NAME_CN}"
        project = self.settings.project_name
        suffix = f" [{project}]" if project else ""
        self.setWindowTitle(f"{APP_NAME}{middle}{suffix}")

    def project_root(self) -> Path:
        """当前项目目录（没有项目时退回默认工作目录，仅用于子进程 cwd）。"""
        if self.settings.project_name and self.settings.app_root:
            return Path(self.settings.app_root)
        return runtime.workspace_dir()

    # ------------------------------------------------------------------
    # 项目（首页「项目管理」调用）
    # ------------------------------------------------------------------
    def apply_project(self, name: str, location: str) -> tuple[bool, str]:
        """创建 / 打开项目：填好四步路径、重建界面并进入第一步。

        返回 ``(是否成功, 说明)``。
        """
        if self.runner.is_running:
            return False, tr("任务运行中，请先等待或取消当前任务。")
        try:
            root = self.settings.apply_project(name, location)
        except OSError as exc:
            return False, tr("无法创建项目：{error}").format(error=exc)
        self.runner.set_workspace(root)
        self.settings.last_page = 1
        self.completed_steps = set()
        self.save_settings()
        self._rebuild_ui()
        self.go_to_step(1)
        self.append_log(tr("—— 已打开项目：{name}（{path}） ——").format(name=name, path=root))
        self.append_log(tr("输出目录：{path}").format(path=root))
        self.show_task_status("ok", tr("项目已就绪：{name}").format(name=name))
        return True, str(root)

    def close_project(self) -> None:
        """关闭当前项目：清空项目路径并回到首页（不删除任何文件）。"""
        self.settings.clear_project()
        self.runner.set_workspace(runtime.workspace_dir())
        self.completed_steps = set()
        self.settings.last_page = 0
        self.save_settings()
        self._rebuild_ui()
        self.append_log(tr("已关闭项目（磁盘上的项目文件未改动）"))
        self.show_task_status("idle", tr("就绪"))

    def _sync_project_state(self) -> None:
        """按「有没有项目」刷新侧栏与标题。"""
        has_project = bool(self.settings.project_name)
        self.sidebar.set_steps_enabled(has_project)
        self._update_title()

    def _rebuild_ui(self) -> None:
        """按当前语言重建界面（菜单、侧栏、四个步骤页都会重新生成）。"""
        if self.runner.is_running:
            # 重建会把页面对象删掉，正在跑的进度回调将无处可去：这里主动断开，
            # 任务照常跑完，结果仍写在项目目录里，只是界面不再实时刷新。
            self._active_page = None
            self.append_log(tr("[界面] 正在运行任务，界面重建后不再实时刷新进度"))
        page = self.settings.last_page
        if page not in range(5):
            page = 0
            self.settings.last_page = 0
            self.save_settings()
        central = self.centralWidget()
        if central is not None:
            central.setParent(None)
            central.deleteLater()
        self.menuBar().clear()
        self._build_ui()
        self._build_menus()
        self.go_to_page(page)
        self._update_title()
        if self.environment is not None:
            # 环境检测结果不会因为换语言而失效，重新渲染到新的侧栏
            self._on_environment_ready(self.environment)

    def set_interface_language(self, code: str) -> None:
        """切换界面语言并立即生效。"""
        if code == current_language():
            return
        set_language(code)
        self.settings.language = code
        self.save_settings()
        self._rebuild_ui()

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("Root")
        central.setAttribute(Qt.WA_StyledBackground, True)
        root = QHBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(12)

        self.sidebar = Sidebar(central, compact=self.settings.sidebar_compact)
        self.sidebar.compact_changed.connect(self._save_sidebar_preference)
        self.sidebar.step_selected.connect(self.go_to_page)
        self.sidebar.settings_clicked.connect(self.open_settings)
        root.addWidget(self.sidebar)

        self.workspace = PanelIsland(central)
        self.workspace.setObjectName("WorkspaceIsland")
        self.workspace.setAttribute(Qt.WA_StyledBackground, True)
        right_layout = QVBoxLayout(self.workspace)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.stack = QStackedWidget(self.workspace)
        right_layout.addWidget(self.stack, 1)

        # 日志面板：包一层容器，左右留出与页面一致的边距，并加一条分隔线，
        # 看起来是「抽屉」而不是贴在窗口边缘的一条色带。
        self.log_area = QWidget(self.workspace)
        log_layout = QVBoxLayout(self.log_area)
        log_layout.setContentsMargins(26, 0, 26, 12)
        log_layout.setSpacing(8)
        self.log_divider = QFrame(self.log_area)
        self.log_divider.setObjectName("Divider")
        self.log_divider.setFrameShape(QFrame.HLine)
        self.log_panel = LogView(self.log_area)
        self.log_panel.setVisible(self.settings.show_log_panel)
        self.log_divider.setVisible(self.settings.show_log_panel)
        log_layout.addWidget(self.log_divider)
        log_layout.addWidget(self.log_panel)
        self.log_area.setVisible(self.settings.show_log_panel)
        right_layout.addWidget(self.log_area)

        self._build_task_bar(self.workspace)
        right_layout.addWidget(self.task_bar)

        root.addWidget(self.workspace, 1)
        self.setCentralWidget(central)

        # 页面在创建时才导入，避免启动时加载全部重依赖
        from .pages.home import HomePage
        from .pages.step1 import Step1Page
        from .pages.step2 import Step2Page
        from .pages.step3 import Step3Page
        from .pages.step4 import Step4Page

        self.pages = {
            0: HomePage(self),
            1: Step1Page(self),
            2: Step2Page(self),
            3: Step3Page(self),
            4: Step4Page(self),
            5: DocumentationPage(self),
        }
        for page in self.pages.values():
            self.stack.addWidget(page)

        self._sync_project_state()
        initial_page = self.settings.last_page
        if initial_page not in range(5):
            initial_page = 0
            self.settings.last_page = 0
            self.save_settings()
        self.go_to_page(initial_page)

    def _save_sidebar_preference(self, compact: bool) -> None:
        self.settings.sidebar_compact = compact
        self.save_settings()

    def _build_task_bar(self, parent: QWidget) -> None:
        self.task_bar = QWidget(parent)
        self.task_bar.setObjectName("TaskBar")
        self.task_bar.setAttribute(Qt.WA_StyledBackground, True)
        self.task_bar.setFixedHeight(48)
        layout = hbox(self.task_bar, margins=(18, 8, 18, 8), spacing=14)

        self.task_status = QLabel(tr("就绪"), self.task_bar)
        self.task_status.setObjectName("TaskStatus")
        self.task_status.setProperty("state", "idle")
        self.task_status.setMinimumWidth(100)

        self.task_progress = QProgressBar(self.task_bar)
        self.task_progress.setFixedWidth(180)
        self.task_progress.setFixedHeight(8)
        self.task_progress.setTextVisible(False)
        self.task_progress.setVisible(False)

        self.cancel_button = secondary_button("取消", "close")
        self.cancel_button.clicked.connect(self.cancel_job)
        self.cancel_button.setVisible(False)

        self.log_toggle = ghost_button("运行日志", "terminal")
        self.log_toggle.setCheckable(True)
        self.log_toggle.setChecked(self.settings.show_log_panel)
        self.log_toggle.clicked.connect(self._toggle_log)

        layout.addWidget(self.task_status)
        layout.addWidget(self.task_progress)
        layout.addStretch(1)
        layout.addWidget(self.cancel_button)
        layout.addWidget(self.log_toggle)

    # ------------------------------------------------------------------
    # 菜单
    # ------------------------------------------------------------------
    def _build_menus(self) -> None:
        bar = self.menuBar()

        # 应用菜单（macOS 会自动并入「GenoPhe3D」程序菜单）
        app_menu = bar.addMenu(APP_NAME)
        about_action = QAction(tr("关于 {APP_NAME}").format(APP_NAME=APP_NAME), self)
        about_action.setIcon(icon("info", COLORS.primary, 16))
        about_action.setMenuRole(QAction.AboutRole)
        about_action.triggered.connect(self.show_about)
        app_menu.addAction(about_action)

        settings_action = QAction(tr("系统设置…"), self)
        settings_action.setIcon(icon("settings-2", COLORS.primary, 16))
        settings_action.setMenuRole(QAction.PreferencesRole)
        settings_action.setShortcut(QKeySequence(QKeySequence.Preferences))
        settings_action.triggered.connect(self.open_settings)
        app_menu.addAction(settings_action)

        app_menu.addSeparator()
        quit_action = QAction(tr("退出 {APP_NAME}").format(APP_NAME=APP_NAME), self)
        quit_action.setIcon(icon("log-out", COLORS.primary, 16))
        quit_action.setMenuRole(QAction.QuitRole)
        quit_action.setShortcut(QKeySequence(QKeySequence.Quit))
        quit_action.triggered.connect(self.close)
        app_menu.addAction(quit_action)

        # 文件
        file_menu = bar.addMenu(tr("文件"))
        open_workspace = QAction(tr("打开工作目录"), self)
        open_workspace.setIcon(icon("folder-open", COLORS.primary, 16))
        open_workspace.triggered.connect(lambda: open_with_default_app(self.settings.app_root))
        file_menu.addAction(open_workspace)
        reveal_config = QAction(tr("显示配置文件"), self)
        reveal_config.setIcon(icon("file-text", COLORS.primary, 16))
        reveal_config.triggered.connect(lambda: reveal_in_file_manager(self.settings.config_path))
        file_menu.addAction(reveal_config)
        file_menu.addSeparator()
        reveal_outputs = QAction(tr("显示最近的结果目录"), self)
        reveal_outputs.setIcon(icon("folder-output", COLORS.primary, 16))
        reveal_outputs.triggered.connect(self._reveal_latest_output)
        file_menu.addAction(reveal_outputs)

        # 视图
        view_menu = bar.addMenu(tr("视图"))
        for index in (1, 2, 3, 4):
            title = self.pages[index].title_label.text() if index in self.pages else f"Step {index}"
            action = QAction(title, self)
            action.setIcon(icon(STEP_ICONS.get(index, "info"), COLORS.primary, 16))
            action.setShortcut(QKeySequence(f"Ctrl+{index}"))
            action.triggered.connect(lambda _checked=False, i=index: self.go_to_step(i))
            view_menu.addAction(action)
        view_menu.addSeparator()
        toggle_log = QAction(tr("运行日志"), self)
        toggle_log.setIcon(icon("terminal", COLORS.primary, 16))
        toggle_log.setCheckable(True)
        toggle_log.setChecked(self.settings.show_log_panel)
        toggle_log.setShortcut(QKeySequence("Ctrl+L"))
        toggle_log.triggered.connect(lambda checked: self._set_log_visible(bool(checked)))
        view_menu.addAction(toggle_log)
        self.log_toggle.toggled.connect(toggle_log.setChecked)

        # 帮助
        help_menu = bar.addMenu(tr("帮助"))
        usage = QAction(tr("使用说明"), self)
        usage.setIcon(icon("book-open", COLORS.primary, 16))
        usage.triggered.connect(self.show_usage)
        help_menu.addAction(usage)
        env_action = QAction(tr("环境检测…"), self)
        env_action.setIcon(icon("cpu", COLORS.primary, 16))
        env_action.triggered.connect(self.open_settings)
        help_menu.addAction(env_action)

    def _reveal_latest_output(self) -> None:
        candidates = [
            self.settings.step4_output,
            self.settings.step3_output,
            self.settings.step2_out,
            self.settings.step1_output_dir,
            self.settings.app_root,
        ]
        for candidate in candidates:
            if candidate and Path(candidate).exists():
                reveal_in_file_manager(candidate)
                return
        self.show_task_status("warn", tr("还没有可显示的结果目录"))

    def show_about(self) -> None:
        """关于：与界面其它位置一致的「中文 + 英文小字」排版，英文界面只有英文。"""
        box = QMessageBox(self)
        box.setIconPixmap(app_icon_pixmap(64))
        box.setWindowTitle(tr("关于 {APP_NAME}").format(APP_NAME=APP_NAME))
        box.setTextFormat(Qt.RichText)
        box.setText(self._about_html())
        box.setStandardButtons(QMessageBox.Ok)
        box.setMinimumWidth(660)
        box.exec()

    def _about_html(self) -> str:
        """「关于」对话框的正文。"""
        project = self.settings.project_name or tr("尚未创建项目")
        runtime_note = (
            tr("随程序内置环境（{version}）").format(version=APP_VERSION)
            if runtime.is_frozen()
            else tr("源码模式 · Python {python}").format(python=self.settings.python_executable)
        )
        rows = [
            ("分析流程", f"{PIPELINE_NAME} 1.0"),
            ("软件版本", APP_VERSION),
            ("四步分析", tr("图像分割与颜色提取 → 颜色校正 → Multi-ResNet 表型预测 → SHAP 与 GWAS 解释")),
            ("运行方式", runtime_note),
            ("当前项目", f"{project} · {self.project_root()}"),
            ("内置数据", str(datastore.data_root())),
            ("稳定性", tr("每一步分析都在独立子进程中运行，深度学习框架崩溃不会带走界面")),
        ]
        body = "".join(_about_row(title, value) for title, value in rows)
        subtitle = "" if is_english() else f" &nbsp;<span style='color:#5d8189;'>{APP_NAME_CN}</span>"
        return (
            f"<p style='margin:0 0 10px 0; font-size:15px;'><b>{APP_NAME}</b>"
            f"{subtitle}</p>"
            f"<table cellspacing='0' cellpadding='0'>{body}</table>"
        )

    def show_usage(self) -> None:
        self.go_to_page(5)

    # ------------------------------------------------------------------
    # 导航
    # ------------------------------------------------------------------
    def go_to_page(self, index: int) -> None:
        """切换到某一页：0 是项目首页，1…4 是分析步骤，5 是软件文档。"""
        index = max(0, min(5, int(index)))
        if 1 <= index <= 4 and not self.settings.project_name:
            # 没有项目时不允许进入分析页：回到首页并提示
            self.show_task_status("warn", tr("请先在首页创建或打开项目"))
            index = 0
        self.stack.setCurrentIndex(index)
        self.sidebar.set_active_step(index)
        # Keep the embedded Chromium page transient: if its renderer is
        # unavailable on a machine, the next launch must recover to the home
        # page instead of immediately reopening the page that failed.
        self.settings.last_page = 0 if index == 5 else index
        page = self.pages.get(index)
        if page is not None:
            page.activate()

    def go_to_step(self, index: int) -> None:
        """切换到某个分析步骤（1…4）。"""
        self.go_to_page(max(1, min(4, int(index))))

    def mark_step_complete(self, index: int) -> None:
        self.completed_steps.add(index)
        self.sidebar.set_step_complete(index, True)

    # ------------------------------------------------------------------
    # 任务调度
    # ------------------------------------------------------------------
    def job_running(self) -> bool:
        return self.runner.is_running

    def run_job(self, page, commands: list[Command], extra_env: dict[str, str] | None = None) -> bool:
        if self.runner.is_running:
            return False
        self._active_page = page
        if not self.log_panel.isVisible():
            self._set_log_visible(True)
        self.append_log(tr("—— 开始执行：{title} ——").format(title=page.title_label.text()))
        try:
            self.runner.run(commands, extra_env)
        except Exception as exc:  # noqa: BLE001 - 运行前的配置错误
            self.show_task_status("error", tr("无法启动任务：{exc}").format(exc=exc))
            return False
        self._set_running_ui(True)
        self.show_task_status("running", tr("任务运行中…"))
        return True

    def cancel_job(self) -> None:
        if self.runner.is_running:
            self.runner.cancel()

    def _set_running_ui(self, running: bool) -> None:
        self.cancel_button.setVisible(running)
        self.task_progress.setVisible(running)
        if running:
            self.task_progress.setRange(0, 100)
            self.task_progress.setValue(0)
        else:
            self.task_progress.setRange(0, 100)
            self.task_progress.setValue(100)
            QTimer.singleShot(1500, lambda: self.task_progress.setVisible(False))

    def show_task_status(self, state: str, text: str) -> None:
        self.task_status.setProperty("state", state)
        self.task_status.style().unpolish(self.task_status)
        self.task_status.style().polish(self.task_status)
        self.task_status.setText(text)

    def _on_command_started(self, label: str, command_line: str) -> None:
        self.show_task_status("running", tr("正在执行：{label}").format(label=label))

    def _on_progress(self, payload: dict) -> None:
        current = payload.get("current")
        total = payload.get("total")
        if current is not None and total:
            fraction = max(0.0, min(1.0, float(current) / float(total)))
            self.task_progress.setRange(0, 100)
            self.task_progress.setValue(int(fraction * 100))
        message = payload.get("message")
        if message:
            self.show_task_status("running", str(message))
        self._call_page("on_progress", payload)

    def _on_result(self, payload: dict) -> None:
        self._call_page("on_result", payload)

    def _call_page(self, method: str, *args) -> None:
        """安全调用当前页面的回调（页面可能已被界面重建删除）。"""
        page = self._active_page
        if page is None:
            return
        callback = getattr(page, method, None)
        if callback is None:
            return
        try:
            callback(*args)
        except RuntimeError:
            # C++ 对象已被删除（语言切换/重建界面）——忽略这次回调
            self._active_page = None

    def _on_job_finished(self, ok: bool, message: str) -> None:
        self._set_running_ui(False)
        self.show_task_status("ok" if ok else "error", message)
        self._call_page("on_finished", ok, message)
        self._active_page = None
        self.save_settings()

    # ------------------------------------------------------------------
    # 日志
    # ------------------------------------------------------------------
    def append_log(self, text: str) -> None:
        self.log_panel.append(text)

    def _toggle_log(self) -> None:
        self._set_log_visible(self.log_toggle.isChecked())

    def _set_log_visible(self, visible: bool) -> None:
        # 容器、分隔线与日志面板一起显示/隐藏，边距才不会在收起时留下空白
        self.log_area.setVisible(visible)
        self.log_panel.setVisible(visible)
        self.log_divider.setVisible(visible)
        self.log_toggle.setChecked(visible)
        self.settings.show_log_panel = visible

    # ------------------------------------------------------------------
    # 环境检测
    # ------------------------------------------------------------------
    def _start_environment_probe(self) -> None:
        self._probe = EnvironmentProbe(
            "" if runtime.is_frozen() else (self.settings.python_executable or executable_python())
        )
        self._probe.finished.connect(self._on_environment_ready, Qt.QueuedConnection)
        Thread(target=self._probe.run, name="genophe3d-environment", daemon=True).start()

    def _on_environment_ready(self, report: object) -> None:
        self.environment = report  # type: ignore[assignment]
        report = self.environment
        if report is None:
            return
        if report.error:
            if getattr(report, "probe_failed", False):
                # 子进程被 OpenMP / 共享内存之类的运行时问题挡住，并不代表缺依赖
                self.sidebar.set_env_text(tr("环境自检未完成 · 可直接运行分析"), "warn")
            else:
                self.sidebar.set_env_text(
                    tr("环境检测失败：{error}").format(error=report.error), "error"
                )
            if getattr(report, "detail", ""):
                self.append_log(tr("[环境检测] ") + report.detail.replace("\n", "\n" + tr("[环境检测] ")))
            return
        steps = {key: report.step(key) for key in ("step1", "step2", "step3", "step4", "plots")}
        missing = [key for key, item in steps.items() if not item.ok]
        if missing:
            labels = {"step1": tr("步骤1"), "step2": tr("步骤2"), "step3": tr("步骤3"),
                      "step4": tr("步骤4"), "plots": tr("绘图")}
            self.sidebar.set_env_text(
                tr("缺少依赖：") + tr_join(labels.get(key, key) for key in missing), "warn"
            )
            if getattr(report, "error", ""):
                self.append_log(
                    tr("[环境检测] 探测子进程未成功：{error}").format(error=report.error)
                )
        else:
            suffix = tr("内置环境") if runtime.is_frozen() else f"Python {report.python_version}"
            self.sidebar.set_env_text(tr("分析环境就绪 · {suffix}").format(suffix=suffix), "ok")
            notes = getattr(report, "notes", None)
            if notes:
                self.append_log(tr("[环境检测] 正常（子进程环境：{notes}）").format(
                    notes="、".join(notes)))

    def open_settings(self) -> None:
        from .pages.settings_dialog import SettingsDialog

        try:
            dialog = SettingsDialog(self)
        except Exception as exc:  # noqa: BLE001 - 打不开设置时给出可读的提示
            import traceback

            detail = traceback.format_exc()
            self.append_log(detail)
            QMessageBox.critical(
                self,
                tr("无法打开设置"),
                tr("系统设置窗口打开失败：{error}").format(error=exc),
                QMessageBox.Ok,
            )
            return
        dialog.raise_()
        dialog.activateWindow()
        dialog.exec()

    # ------------------------------------------------------------------
    # 设置持久化
    # ------------------------------------------------------------------
    def save_settings(self) -> None:
        try:
            self.settings.save()
        except OSError:
            pass

    def restore_geometry(self) -> None:
        from PySide6.QtCore import QByteArray

        geometry = self.settings.window_geometry
        if geometry:
            try:
                self.restoreGeometry(QByteArray.fromBase64(geometry.encode("ascii")))
            except Exception:  # noqa: BLE001 - 几何信息损坏时使用默认尺寸
                pass

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt 接口
        if self.runner.is_running:
            self.runner.cancel()
        if hasattr(self, "_probe"):
            self._probe.finished.disconnect(self._on_environment_ready)
        self.settings.window_geometry = bytes(self.saveGeometry().toBase64()).decode("ascii")
        self.save_settings()
        super().closeEvent(event)
