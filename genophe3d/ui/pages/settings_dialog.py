"""系统设置对话框。"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QListView, QScrollArea, QWidget

from ...branding import APP_NAME, APP_VERSION
from ...core import datastore, env_check, runtime
from ...core.utils import reveal_in_file_manager
from ...i18n import LANGUAGES, current_language, tr, tr_join
from ..data_card import DataCard
from ..icons import pixmap
from ..components import (
    Banner,
    Card,
    DataTable,
    FieldRow,
    ghost_button,
    hbox,
    primary_button,
    secondary_button,
    vbox,
)
from ..theme import COLORS

STEP_LABELS = {
    "step1": "步骤1：图像分割",
    "step2": "步骤2：颜色校正",
    "step3": "步骤3：表型预测",
    "step4": "步骤4：模型解释",
    "plots": "图件绘制",
}


class SettingsDialog(QDialog):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window_ref = window
        self.setWindowTitle(tr("系统设置"))
        self.resize(880, 700)

        root = vbox(self, margins=(18, 18, 18, 18), spacing=14)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        content = QWidget()
        content_layout = vbox(content, margins=(0, 0, 6, 0), spacing=14)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        # ---- 当前项目 ----
        project_card = Card("当前项目", "四步分析的结果都保存在项目文件夹里", content,
                            icon="folder-tree")
        project_row = QWidget(project_card)
        project_layout = hbox(project_row, spacing=12)
        project_icon = QLabel(project_row)
        project_icon.setFixedSize(16, 16)
        project_icon.setAlignment(Qt.AlignCenter)
        project_icon.setPixmap(pixmap("folder-pen", 16, COLORS.text_faint))
        project_label = QLabel(tr("项目名称"))
        project_label.setObjectName("FieldLabel")
        project_label.setFixedWidth(150)
        project_name = window.settings.project_name or tr("未命名")
        project_value = QLabel(f"{project_name} · {window.project_root()}")
        project_value.setObjectName("HintText")
        project_value.setWordWrap(True)
        switch_project = secondary_button("新建或切换项目…", "folder-open")
        switch_project.clicked.connect(self._switch_project)
        open_project = ghost_button("打开项目文件夹", "folder-open")
        open_project.clicked.connect(
            lambda: reveal_in_file_manager(str(window.project_root()))
        )
        project_layout.addWidget(project_icon)
        project_layout.addWidget(project_label)
        project_layout.addWidget(project_value, 1)
        project_layout.addWidget(open_project)
        project_layout.addWidget(switch_project)
        project_card.add_widget(project_row)
        content_layout.addWidget(project_card)

        # ---- 界面语言 ----
        ui_card = Card("界面与语言", "切换后界面会立即按所选语言重建，并把选择记住",
                       content, icon="languages")
        language_row = QWidget(ui_card)
        language_layout = hbox(language_row, spacing=12)
        language_icon = QLabel(language_row)
        language_icon.setFixedSize(16, 16)
        language_icon.setAlignment(Qt.AlignCenter)
        language_icon.setPixmap(pixmap("languages", 16, COLORS.text_faint))
        language_label = QLabel(tr("界面语言"))
        language_label.setObjectName("FieldLabel")
        language_label.setFixedWidth(150)
        self.language_combo = QComboBox(language_row)
        language_view = QListView(self.language_combo)
        language_view.setObjectName("LanguagePopup")
        language_view.setSpacing(0)
        language_view.setUniformItemSizes(True)
        language_view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.language_combo.setView(language_view)
        for code, label in LANGUAGES.items():
            self.language_combo.addItem(label, code)
        self.language_combo.setCurrentIndex(
            max(0, self.language_combo.findData(current_language()))
        )
        self.language_combo.setMinimumWidth(180)
        language_layout.addWidget(language_icon)
        language_layout.addWidget(language_label)
        language_layout.addWidget(self.language_combo)
        language_layout.addStretch(1)
        ui_card.add_widget(language_row)

        for label_text, value_text, opener in (
            (tr("安装目录"), str(datastore.install_dir()), None),
            (tr("配置文件"), str(window.settings.config_path), None),
        ):
            row = QWidget(ui_card)
            layout = hbox(row, spacing=12)
            icon_label = QLabel(row)
            icon_label.setFixedSize(16, 16)
            icon_label.setAlignment(Qt.AlignCenter)
            icon_label.setPixmap(pixmap("folder-tree", 16, COLORS.text_faint))
            name_label = QLabel(label_text)
            name_label.setObjectName("FieldLabel")
            name_label.setFixedWidth(150)
            value_label = QLabel(value_text)
            value_label.setObjectName("HintText")
            value_label.setWordWrap(True)
            layout.addWidget(icon_label)
            layout.addWidget(name_label)
            layout.addWidget(value_label, 1)
            if opener is not None:
                button = ghost_button("在文件夹中显示", "folder-open")
                button.clicked.connect(opener)
                layout.addWidget(button)
            ui_card.add_widget(row)
        content_layout.addWidget(ui_card)

        # ---- 内置数据（可修改 / 可删除） ----
        self.data_card = DataCard(window, content, title="内置数据",
                                  subtitle="模型权重、色卡与参考数据都在安装目录下，可直接修改或删除")
        content_layout.addWidget(self.data_card)

        # ---- 运行环境 ----
        env_card = Card("运行环境", "分析脚本使用下面的 Python 解释器运行（应与界面一致）", content,
                        icon="cpu")
        self.python_row = FieldRow("Python 解释器", dialog="open_file",
                                   placeholder="python", label_width=150,
                                   tooltip="需要安装 numpy / pandas / torch / ultralytics / tensorflow / shap",
                                   icon="terminal")
        if runtime.is_frozen():
            # 打包版本自带完整分析环境，不需要也无法指定解释器
            self.python_row.set_value("随程序内置（无需配置）")
            self.python_row.choose_button.setEnabled(False)
            self.python_row.field.setEnabled(False)
            self.python_row.label.setToolTip("打包版本已内置完整分析环境；源码运行时才会使用外部解释器。")
        else:
            self.python_row.set_value(window.settings.python_executable)
        env_card.add_widget(self.python_row)

        buttons = QWidget(env_card)
        buttons_layout = hbox(buttons, spacing=10)
        self.recheck_button = primary_button("重新检测", "refresh")
        self.recheck_button.clicked.connect(self._recheck)
        self.copy_button = secondary_button("复制环境信息", "copy")
        self.copy_button.clicked.connect(self._copy_report)
        buttons_layout.addWidget(self.recheck_button)
        buttons_layout.addWidget(self.copy_button)
        buttons_layout.addStretch(1)
        env_card.add_widget(buttons)

        self.banner = Banner("", "info", env_card)
        env_card.add_widget(self.banner)

        self.module_table = DataTable(["步骤", "需要的依赖", "状态", "版本"], env_card)
        self.module_table.set_column_widths([190, -1, 120, 260])
        env_card.add_widget(self.module_table)
        content_layout.addWidget(env_card)

        # ---- 路径与配置 ----
        path_card = Card("项目路径", "软件按项目结构自动定位模型、测试数据与结果目录", content,
                         icon="folder-tree")
        project_row = QWidget(path_card)
        project_layout = hbox(project_row, spacing=10)
        project_icon = QLabel(project_row)
        project_icon.setFixedSize(16, 16)
        project_icon.setAlignment(Qt.AlignCenter)
        project_icon.setPixmap(pixmap("folder-open", 16, COLORS.text_faint))
        project_label = QLabel(tr("项目文件夹"))
        project_label.setObjectName("FieldLabel")
        project_label.setFixedWidth(150)
        project_value = QLabel(
            str(window.project_root()) if window.settings.project_name
            else tr("尚未创建项目（在首页「项目管理」里创建）")
        )
        project_value.setObjectName("HintText")
        project_value.setWordWrap(True)
        project_value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        open_project = ghost_button("在文件夹中显示", "folder-open")
        open_project.setEnabled(bool(window.settings.project_name))
        open_project.clicked.connect(
            lambda: reveal_in_file_manager(str(window.project_root()))
        )
        project_layout.addWidget(project_icon)
        project_layout.addWidget(project_label)
        project_layout.addWidget(project_value, 1)
        project_layout.addWidget(open_project)
        path_card.add_widget(project_row)

        config_row = QWidget(path_card)
        config_layout = hbox(config_row, spacing=10)
        config_icon = QLabel(config_row)
        config_icon.setFixedSize(16, 16)
        config_icon.setAlignment(Qt.AlignCenter)
        config_icon.setPixmap(pixmap("file-text", 16, COLORS.text_faint))
        config_label = QLabel(tr("配置文件"))
        config_label.setObjectName("FieldLabel")
        config_label.setFixedWidth(150)
        config_value = QLabel(str(window.settings.config_path))
        config_value.setObjectName("HintText")
        open_config = ghost_button("在文件夹中显示", "folder-open")
        open_config.clicked.connect(lambda: reveal_in_file_manager(window.settings.config_path))
        reset_params = ghost_button("重置全部高级参数", "refresh-ccw")
        reset_params.clicked.connect(self._reset_params)
        config_layout.addWidget(config_icon)
        config_layout.addWidget(config_label)
        config_layout.addWidget(config_value, 1)
        config_layout.addWidget(open_config)
        config_layout.addWidget(reset_params)
        path_card.add_widget(config_row)
        content_layout.addWidget(path_card)

        # ---- 关于 ----
        about = Card("关于", "", content, icon="info")
        about.add_widget(QLabel(
            tr("{app} 桌面分析平台\n").format(app=APP_NAME)
            + tr("版本 {version}\n\n").format(version=APP_VERSION)
            + tr("分析流程：图像分割与颜色提取 → 颜色校正 → Multi-ResNet 表型预测 → SHAP 与 GWAS 解释。\n")
            + tr("所有分析均在独立子进程中运行，界面不会因为深度学习框架崩溃而中断。")
        ))
        content_layout.addWidget(about)
        content_layout.addStretch(1)

        footer = QWidget(self)
        footer_layout = hbox(footer, spacing=10)
        footer_layout.addStretch(1)
        close = primary_button("保存", "check")
        close.clicked.connect(self.accept)
        footer_layout.addWidget(close)
        root.addWidget(footer)

        self._refresh(window.environment)

    # ------------------------------------------------------------------
    def _refresh(self, report) -> None:
        if report is None:
            self.banner.set_state("info", tr("正在检测环境…"))
            return
        if report.error:
            if getattr(report, "probe_failed", False):
                self.banner.set_state(
                    "warn",
                    tr("环境自检未完成：{error}\n"
                       "这是子进程启动时的运行时冲突（OpenMP / 共享内存），不代表缺少依赖，"
                       "分析步骤仍可正常运行；可点「重新检测」再试一次。").format(error=report.error),
                )
            else:
                self.banner.set_state("error", tr("环境检测失败：{error}").format(error=report.error))
            detail = getattr(report, "detail", "")
            if detail:
                self.banner.setToolTip(detail)
                self.window_ref.append_log(
                    tr("[环境检测] ") + detail.replace("\n", "\n" + tr("[环境检测] ")))
            return
        rows = []
        ok_count = 0
        for key, label in STEP_LABELS.items():
            step_env = report.step(key)
            modules = env_check.STEP_MODULES.get(key, ())
            names = tr_join(env_check.MODULE_LABELS.get(name, name) for name in modules)
            versions = []
            for name in modules:
                info = step_env.modules.get(name, {})
                version = info.get("version", "") or (
                    tr("缺失") if not info.get("ok") else tr("已安装"))
                versions.append(f"{env_check.MODULE_LABELS.get(name, name)} {version}")
            rows.append([
                tr(label),
                names,
                tr("就绪") if step_env.ok else tr("缺失依赖"),
                " · ".join(versions),
            ])
            ok_count += 1 if step_env.ok else 0
        self.module_table.set_rows(rows, row_height=40)
        state = "ok" if ok_count == len(STEP_LABELS) else "warn"
        summary = (
            f"Python {report.python_version} · {report.platform} · "
            + tr("{ok}/{total} 个环节依赖完整").format(ok=ok_count, total=len(STEP_LABELS))
        )
        if ok_count < len(STEP_LABELS):
            # 自检失败时给一条可操作的建议：先重新检测，再对照日志里的完整输出
            summary += "\n" + tr("可以先点「重新检测」再试；若仍缺失，请把下面的表格与运行日志一起反馈。")
            notes = getattr(report, "notes", None)
            if notes:
                summary += "\n" + tr("自检子进程使用的环境：{notes}").format(notes="、".join(notes))
        self.banner.set_state(state, summary)

    def _recheck(self) -> None:
        python = "" if runtime.is_frozen() else self.python_row.value()
        self.banner.set_state("info", tr("正在检测环境…"))
        self.recheck_button.setEnabled(False)
        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()
        report = env_check.probe(python)
        self.window_ref.environment = report
        if not runtime.is_frozen():
            self.window_ref.settings.python_executable = python
            self.window_ref.runner._python = python  # noqa: SLF001 - 设置新的解释器
        self.window_ref.sidebar.set_env_text(
            (tr("分析环境就绪 · 内置环境") if runtime.is_frozen()
             else tr("分析环境就绪 · Python {version}").format(version=report.python_version))
            if report.all_ok
            else tr("部分依赖缺失"),
            "ok" if report.all_ok else "warn",
        )
        self._refresh(report)
        self.recheck_button.setEnabled(True)

    def _copy_report(self) -> None:
        report = self.window_ref.environment
        from PySide6.QtWidgets import QApplication

        if report is None:
            return
        lines = [
            f"{APP_NAME} {tr('环境信息')}",
            tr("{label}：{value}").format(label=tr("解释器"), value=report.python),
            f"Python: {report.python_version}",
        ]
        for key, label in STEP_LABELS.items():
            step_env = report.step(key)
            status = tr("就绪") if step_env.ok else tr("缺少 ") + tr_join(step_env.missing)
            lines.append(tr("{label}：{status}").format(label=tr(label), status=status))
            for name, info in step_env.modules.items():
                lines.append(f"    {name} {info.get('version', '')}")
        QApplication.clipboard().setText("\n".join(lines))
        self.banner.set_state("ok", tr("环境信息已复制到剪贴板"))

    def _reset_params(self) -> None:
        self.window_ref.settings.param_overrides = {}
        self.window_ref.save_settings()
        self.banner.set_state("ok", tr("高级参数已重置为默认值（重新打开软件后生效）"))

    def _switch_project(self) -> None:
        """新建或切换到另一个项目：回到首页的「项目管理」操作。"""
        window = self.window_ref
        window.settings.last_page = 0
        self.accept()
        QTimer.singleShot(0, lambda: window.go_to_page(0))

    # ------------------------------------------------------------------
    def accept(self) -> None:
        """先保存当前选项，再关闭；语言变化后重建主界面。"""
        code = self.language_combo.currentData() or current_language()
        self.window_ref.settings.language = str(code)
        self.window_ref.save_settings()
        super().accept()
        window = self.window_ref
        if code != current_language():
            QTimer.singleShot(0, lambda: window.set_interface_language(str(code)))
