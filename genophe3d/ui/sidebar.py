"""左侧导航栏。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QWidget

from ..branding import APP_NAME, APP_VERSION, PIPELINE_NAME, STEP_ICONS, STEP_TITLES
from ..i18n import current_language, tr
from .components import hbox, vbox
from .icons import pixmap
from .theme import COLORS

#: 侧栏宽度：英文步骤名更长，留得比中文宽一些，但不至于占掉太多分析区
SIDEBAR_WIDTH = {"zh": 244, "en": 296}
#: 导航项字号：英文名更长，字号略小一点，常见窗口下都能一行放下
NAV_TITLE_SIZE = {"zh": 14.0, "en": 13.0}
NAV_SUBTITLE_SIZE = 11.0


class NavItem(QFrame):
    """一个步骤导航项：序号圆圈 + 步骤图标 + 名称 + 完成标记。"""

    clicked = Signal(int)

    def __init__(
        self,
        index: int,
        cn: str,
        en_title: str,
        icon_name: str,
        badge: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.index = index
        self.setObjectName("NavItem")
        self.setProperty("active", "false")
        self.setProperty("disabled", "false")
        self.setAttribute(Qt.WA_Hover, True)
        self.setMinimumHeight(64)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self._enabled = True
        self._active = False
        language = current_language()
        self._title_size = NAV_TITLE_SIZE.get(language, NAV_TITLE_SIZE["zh"])

        layout = hbox(self, margins=(12, 8, 12, 8), spacing=11)
        self.badge = QLabel(badge, self)
        self.badge.setObjectName("NavIndex")
        self.badge.setAlignment(Qt.AlignCenter)
        self.badge.setProperty("active", "false")
        self.badge.setProperty("done", "false")
        self.badge.setFixedSize(24, 24)
        self.badge.setVisible(bool(badge))

        self.glyph = QLabel(self)
        self.glyph.setFixedSize(20, 20)
        self.glyph.setAlignment(Qt.AlignCenter)
        self._icon_name = icon_name
        self._paint_glyph(active=False)

        text_block = QWidget(self)
        text_layout = vbox(text_block, spacing=1)
        # 英文界面下主标题用英文名，副标题留空，避免同一行出现两种语言
        primary = en_title if current_language() == "en" else cn
        secondary = "" if current_language() == "en" else en_title
        self.title = QLabel(primary, text_block)
        self.subtitle = QLabel(secondary, text_block)
        # 英文步骤名较长（Segmentation / Interpretation），换行显示而不是省略，
        # 侧栏窄窗口下也能读全。
        self.subtitle.setWordWrap(True)
        self.subtitle.setToolTip(f"{cn} · {en_title}")
        self.subtitle.setVisible(bool(secondary))
        self._subtitle_text = secondary
        for text_label in (self.title, self.subtitle):
            text_label.setMinimumWidth(60)
        text_layout.addWidget(self.title)
        text_layout.addWidget(self.subtitle)

        self.state_icon = QLabel(self)
        self.state_icon.setFixedSize(18, 18)
        self.state_icon.setAlignment(Qt.AlignCenter)

        layout.addWidget(self.badge)
        layout.addWidget(self.glyph)
        layout.addWidget(text_block, 1)
        layout.addWidget(self.state_icon)
        self._apply_text_style()

    def _apply_text_style(self) -> None:
        """按「是否选中 / 是否可用」刷新两行文字的颜色与字号。"""
        if not self._enabled:
            title_color, subtitle_color = "rgba(230,242,245,0.42)", "rgba(220,234,238,0.28)"
        elif self._active:
            title_color, subtitle_color = "#FFFFFF", "rgba(255,255,255,0.72)"
        else:
            title_color, subtitle_color = "#E6F2F5", "rgba(220,234,238,0.60)"
        weight = "; font-weight: 700" if self._active else ""
        self.title.setStyleSheet(
            f"color: {title_color}; font-size: {self._title_size:g}px{weight};"
        )
        self.subtitle.setStyleSheet(
            f"color: {subtitle_color}; font-size: {NAV_SUBTITLE_SIZE:g}px;"
        )

    def _paint_glyph(self, active: bool) -> None:
        color = "#FFFFFF" if active else "#8FBAC4"
        self.glyph.setPixmap(pixmap(self._icon_name, 20, color))

    def mousePressEvent(self, event):  # noqa: N802 - Qt 接口
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.index)
        super().mousePressEvent(event)

    def set_enabled(self, enabled: bool) -> None:
        """未创建项目时禁用步骤项（仍然可以点击，主窗口会提示先建项目）。"""
        self._enabled = bool(enabled)
        self.setProperty("disabled", "false" if enabled else "true")
        self.setCursor(Qt.PointingHandCursor if enabled else Qt.ForbiddenCursor)
        self._apply_text_style()
        self._repolish()

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        self.setProperty("active", "true" if active else "false")
        self.badge.setProperty("active", "true" if active else "false")
        self._paint_glyph(active)
        self._apply_text_style()
        self._repolish()

    def set_complete(self, complete: bool) -> None:
        self.badge.setProperty("done", "true" if complete else "false")
        if complete:
            self.state_icon.setPixmap(pixmap("check", 16, COLORS.success))
        else:
            self.state_icon.setPixmap(pixmap("", 1))
        self._repolish()

    def _repolish(self) -> None:
        for widget in (self, self.badge):
            widget.style().unpolish(widget)
            widget.style().polish(widget)


class Sidebar(QWidget):
    """品牌区 + 步骤导航 + 底部工具。"""

    step_selected = Signal(int)
    settings_clicked = Signal()

    def __init__(self, parent: QWidget | None = None, width: int | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        # 英文步骤名更长，侧栏相应加宽，避免标题被截断
        if width is None:
            width = SIDEBAR_WIDTH.get(current_language(), SIDEBAR_WIDTH["zh"])
        self.setFixedWidth(width)
        layout = vbox(self, margins=(0, 0, 0, 12), spacing=0)

        header = QWidget(self)
        header.setObjectName("SidebarHeader")
        header.setAttribute(Qt.WA_StyledBackground, True)
        header_layout = vbox(header, margins=(20, 20, 20, 18), spacing=2)
        brand = QLabel(APP_NAME, header)
        brand.setObjectName("BrandTitle")
        subtitle = QLabel(tr("{PIPELINE_NAME} · 鲍鱼颜色表型分析").format(PIPELINE_NAME=PIPELINE_NAME),
                          header)
        subtitle.setObjectName("BrandSubtitle")
        header_layout.addWidget(brand)
        header_layout.addWidget(subtitle)
        layout.addWidget(header)

        self.items: dict[int, NavItem] = {}

        project_section = QLabel(tr("项目管理"), self)
        project_section.setObjectName("SidebarSection")
        project_row = QWidget(self)
        project_layout = hbox(project_row, margins=(20, 8, 20, 6), spacing=7)
        project_icon = QLabel(project_row)
        project_icon.setFixedSize(13, 13)
        project_icon.setAlignment(Qt.AlignCenter)
        project_icon.setPixmap(pixmap("folder-pen", 13, "#7FA9B4"))
        project_layout.addWidget(project_icon)
        project_layout.addWidget(project_section)
        project_layout.addStretch(1)
        layout.addWidget(project_row)

        home_item = NavItem(0, "项目管理", "Projects", "folder-pen", parent=self)
        home_item.clicked.connect(self.step_selected.emit)
        home_wrapper = QWidget(self)
        home_layout = hbox(home_wrapper, margins=(12, 2, 12, 2))
        home_layout.addWidget(home_item)
        layout.addWidget(home_wrapper)
        self.items[0] = home_item

        section = QLabel(tr("分析流程"), self)
        section.setObjectName("SidebarSection")
        section_row = QWidget(self)
        section_layout = hbox(section_row, margins=(20, 8, 20, 6), spacing=7)
        section_icon = QLabel(section_row)
        section_icon.setFixedSize(13, 13)
        section_icon.setAlignment(Qt.AlignCenter)
        section_icon.setPixmap(pixmap("workflow", 13, "#7FA9B4"))
        section_layout.addWidget(section_icon)
        section_layout.addWidget(section)
        section_layout.addStretch(1)
        layout.addWidget(section_row)

        for index in (1, 2, 3, 4):
            cn, en_title = STEP_TITLES.get(index, ("", ""))
            item = NavItem(index, cn, en_title, STEP_ICONS.get(index, "images"),
                           badge=str(index), parent=self)
            item.clicked.connect(self.step_selected.emit)
            wrapper = QWidget(self)
            wrapper_layout = hbox(wrapper, margins=(12, 2, 12, 2))
            wrapper_layout.addWidget(item)
            layout.addWidget(wrapper)
            self.items[index] = item

        layout.addStretch(1)

        footer = QFrame(self)
        footer.setObjectName("SidebarFooter")
        footer_layout = vbox(footer, margins=(20, 12, 20, 6), spacing=6)

        env_row = QWidget(footer)
        env_layout = hbox(env_row, spacing=7)
        self.env_icon = QLabel(env_row)
        self.env_icon.setFixedSize(13, 13)
        self.env_icon.setAlignment(Qt.AlignCenter)
        self.env_label = QLabel(tr("环境检测中…"), env_row)
        self.env_label.setStyleSheet("color: rgba(220,234,238,0.72); font-size: 11px;")
        self.env_label.setWordWrap(True)
        env_layout.addWidget(self.env_icon, 0, Qt.AlignTop)
        env_layout.addWidget(self.env_label, 1)
        self.set_env_text(tr("环境检测中…"), "idle")

        settings_row = QWidget(footer)
        settings_layout = hbox(settings_row, margins=(0, 2, 0, 0), spacing=7)
        settings_icon = QLabel(settings_row)
        settings_icon.setFixedSize(14, 14)
        settings_icon.setAlignment(Qt.AlignCenter)
        settings_icon.setPixmap(pixmap("settings-2", 14, "#BFE0E7"))
        self.settings_button = QLabel(tr("设置与环境检测"), settings_row)
        self.settings_button.setCursor(Qt.PointingHandCursor)
        self.settings_button.setStyleSheet(
            "color: #BFE0E7; font-size: 12px; font-weight: 600;"
        )
        settings_layout.addWidget(settings_icon)
        settings_layout.addWidget(self.settings_button)
        settings_layout.addStretch(1)
        for widget in (settings_row, settings_icon, self.settings_button):
            widget.setCursor(Qt.PointingHandCursor)
            widget.mousePressEvent = lambda event: self.settings_clicked.emit()  # type: ignore[assignment]

        version = QLabel(tr("版本 {APP_VERSION}").format(APP_VERSION=APP_VERSION), footer)
        version.setStyleSheet("color: rgba(220,234,238,0.5); font-size: 11px;")
        version_row = QWidget(footer)
        version_layout = hbox(version_row, spacing=7)
        version_icon = QLabel(version_row)
        version_icon.setFixedSize(13, 13)
        version_icon.setAlignment(Qt.AlignCenter)
        version_icon.setPixmap(pixmap("tag", 13, "#6E99A4"))
        version_layout.addWidget(version_icon)
        version_layout.addWidget(version)
        version_layout.addStretch(1)

        footer_layout.addWidget(env_row)
        footer_layout.addWidget(settings_row)
        footer_layout.addWidget(version_row)
        layout.addWidget(footer)

    def set_active_step(self, index: int) -> None:
        for key, item in self.items.items():
            item.set_active(key == index)

    def set_steps_enabled(self, enabled: bool) -> None:
        """没有项目时禁用四个步骤（首页始终可用）。"""
        for index in (1, 2, 3, 4):
            if index in self.items:
                self.items[index].set_enabled(enabled)

    def set_step_complete(self, index: int, complete: bool) -> None:
        if index in self.items:
            self.items[index].set_complete(complete)

    def set_env_text(self, text: str, state: str = "ok") -> None:
        colors = {"ok": "#9BE3B4", "warn": "#F4D08A", "error": "#F3A9A9"}
        color = colors.get(state, "#BFE0E7")
        icons = {"ok": "circle-check", "warn": "triangle-alert", "error": "circle-alert"}
        name = icons.get(state, "clock")
        self.env_icon.setPixmap(pixmap(name, 13, color))
        self.env_icon.setToolTip(text)
        self.env_label.setStyleSheet(f"color: {color}; font-size: 11px;")
        self.env_label.setText(text)
