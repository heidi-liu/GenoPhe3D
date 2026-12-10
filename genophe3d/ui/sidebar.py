"""左侧导航栏。"""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QStyle, QToolButton, QWidget

from ..branding import APP_NAME, APP_VERSION, STEP_ICONS, STEP_TITLES
from ..i18n import current_language, tr
from .components import PanelIsland, hbox, vbox
from .icons import app_icon_pixmap, icon, pixmap, transformed_pixmap

#: 侧栏宽度：英文步骤名更长，留得比中文宽一些，但不至于占掉太多分析区
SIDEBAR_WIDTH = {"zh": 228, "en": 268}
SIDEBAR_COMPACT_WIDTH = 74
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
        self.setMinimumHeight(44)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self._enabled = True
        self._active = False
        language = current_language()
        self._title_size = NAV_TITLE_SIZE.get(language, NAV_TITLE_SIZE["zh"])

        layout = hbox(self, margins=(10, 6, 10, 6), spacing=8)
        self._layout = layout
        self._has_badge = bool(badge)
        self._complete = False
        self.badge = QLabel(badge, self)
        self.badge.setObjectName("NavIndex")
        self.badge.setAlignment(Qt.AlignCenter)
        self.badge.setProperty("active", "false")
        self.badge.setProperty("done", "false")
        self.badge.setFixedSize(24, 24)
        self.badge.setVisible(bool(badge))

        self.glyph = QLabel(self)
        self.glyph.setFixedSize(26, 26)
        self.glyph.setAlignment(Qt.AlignCenter)
        self._icon_name = icon_name
        self._glyph_scale = 1.0
        self._glyph_anim = QVariantAnimation(self)
        self._glyph_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._glyph_anim.valueChanged.connect(self._on_glyph_anim)
        self._paint_glyph(active=False)

        text_block = QWidget(self)
        self._text_block = text_block
        text_layout = vbox(text_block, spacing=1)
        # 英文界面下主标题用英文名，副标题留空，避免同一行出现两种语言
        primary = en_title if current_language() == "en" else cn
        secondary = "" if current_language() == "en" else en_title
        self.title = QLabel(primary, text_block)
        self.title.setWordWrap(True)
        self.setAccessibleName(primary)
        self.setToolTip(primary)
        self.subtitle = QLabel(secondary, text_block)
        # 英文步骤名较长（Segmentation / Interpretation），换行显示而不是省略，
        # 侧栏窄窗口下也能读全。
        self.subtitle.setWordWrap(True)
        self.subtitle.setToolTip(f"{cn} · {en_title}")
        self.subtitle.setVisible(bool(secondary))
        self._subtitle_text = secondary
        for text_label in (self.title, self.subtitle):
            text_label.setMinimumWidth(0)
        text_layout.addWidget(self.title)
        text_layout.addWidget(self.subtitle)

        self.state_icon = QLabel(self)
        self.state_icon.setFixedSize(18, 18)
        self.state_icon.setAlignment(Qt.AlignCenter)
        self.state_icon.hide()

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
        base = pixmap(self._icon_name, 20, color)
        self.glyph.setPixmap(
            transformed_pixmap(base, canvas_size=26, scale=self._glyph_scale)
        )

    def _on_glyph_anim(self, value: float) -> None:
        self._glyph_scale = float(value)
        self._paint_glyph(self._active)

    def _animate_glyph(self, target_scale: float, duration: int = 140) -> None:
        self._glyph_anim.stop()
        self._glyph_anim.setDuration(duration)
        self._glyph_anim.setStartValue(self._glyph_scale)
        self._animate_target = target_scale
        self._glyph_anim.setEndValue(target_scale)
        self._glyph_anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        super().enterEvent(event)
        self._animate_glyph(1.15, 150)

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._animate_glyph(1.0, 150)

    def mousePressEvent(self, event):  # noqa: N802 - Qt 接口
        if event.button() == Qt.LeftButton:
            self._animate_glyph(0.90, 80)
            self.clicked.emit(self.index)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt 接口
        super().mouseReleaseEvent(event)
        self._animate_glyph(1.15 if self.underMouse() else 1.0, 120)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit(self.index)
            event.accept()
            return
        super().keyPressEvent(event)

    def set_compact(self, compact: bool) -> None:
        self.badge.setVisible(self._has_badge and not compact)
        self._text_block.setVisible(not compact)
        self.state_icon.setVisible(self._complete)
        margins = (3, 5, 3, 5) if compact else (10, 6, 10, 6)
        self._layout.setContentsMargins(*margins)
        self._layout.setSpacing(2 if compact else 8)
        self.setMinimumHeight(38 if compact else 44)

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
        self._complete = complete
        self.state_icon.setVisible(complete)
        self.state_icon.setPixmap(pixmap("check", 14, "#9BE3B4") if complete else QPixmap())
        self._repolish()

    def _repolish(self) -> None:
        for widget in (self, self.badge):
            widget.style().unpolish(widget)
            widget.style().polish(widget)


class _AnimatedToolButton(QToolButton):
    """Tool button with smooth icon scale/rotation feedback on hover and press."""

    def __init__(self, parent: QWidget | None = None, *, rotate_deg: float = 0.0) -> None:
        super().__init__(parent)
        self._icon_name = ""
        self._icon_color = "#D3F5FC"
        self._icon_size = 18
        self._rotate_deg = rotate_deg
        self._progress = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def set_animated_icon(self, name: str, color: str, size: int) -> None:
        self._icon_name = name
        self._icon_color = color
        self._icon_size = size
        canvas = size + 4
        self.setIconSize(QSize(canvas, canvas))
        self._render()

    def _render(self) -> None:
        if not self._icon_name:
            return
        canvas = self._icon_size + 4
        base = pixmap(self._icon_name, size=self._icon_size, color=self._icon_color)
        scale = 1.0 + 0.14 * self._progress
        angle = self._rotate_deg * self._progress
        super().setIcon(QIcon(transformed_pixmap(base, canvas_size=canvas, scale=scale, angle=angle)))

    def _on_anim(self, value: float) -> None:
        self._progress = float(value)
        self._render()

    def _animate_to(self, target: float, duration: int = 140) -> None:
        self._anim.stop()
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._progress)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        super().enterEvent(event)
        self._animate_to(1.0, 150)

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)
        self._animate_to(0.0, 150)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._animate_to(-0.65, 80)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        super().mouseReleaseEvent(event)
        self._animate_to(1.0 if self.underMouse() else 0.0, 120)


class Sidebar(PanelIsland):
    """品牌区 + 步骤导航 + 底部工具。"""

    step_selected = Signal(int)
    settings_clicked = Signal()
    compact_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None, width: int | None = None, *, compact: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        # Let QSS border-radius paint anti-aliased corners instead of a 1-bit QRegion mask.
        self.set_rounded_mask(False)
        # 英文步骤名更长，侧栏相应加宽，避免标题被截断
        if width is None:
            width = SIDEBAR_WIDTH.get(current_language(), SIDEBAR_WIDTH["zh"])
        self._expanded_width = width
        self._compact = compact
        self._animation = QPropertyAnimation(self, b"sidebarWidth", self)
        self._animation.setEasingCurve(QEasingCurve.InOutCubic)
        self._animation.finished.connect(self._sync_presentation)
        self.setFixedWidth(width)
        layout = vbox(self, margins=(0, 0, 0, 10), spacing=0)

        header = QWidget(self)
        header.setObjectName("SidebarHeader")
        header.setAttribute(Qt.WA_StyledBackground, True)
        header_layout = vbox(header, margins=(14, 16, 14, 10), spacing=5)

        self.logo = QLabel(header)
        self.logo.setPixmap(app_icon_pixmap(64))
        self.logo.setFixedSize(64, 64)
        self.logo.setAlignment(Qt.AlignCenter)
        self.logo.setAccessibleName(APP_NAME)
        self.logo.setToolTip(APP_NAME)
        header_layout.addWidget(self.logo, 0, Qt.AlignHCenter)

        self.brand = QLabel(APP_NAME, header)
        self.brand.setObjectName("BrandTitle")
        self.brand.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(self.brand)
        self.subtitle = QLabel(tr("颜色表型与基因型预测"), header)
        self.subtitle.setObjectName("BrandSubtitle")
        self.subtitle.setAlignment(Qt.AlignCenter)
        self.subtitle.setWordWrap(True)
        header_layout.addWidget(self.subtitle)

        self.toggle_button = _AnimatedToolButton(header)
        self.toggle_button.setObjectName("SidebarControl")
        self.toggle_button.setFixedSize(34, 30)
        self.toggle_button.setIconSize(QSize(19, 19))
        self.toggle_button.setCursor(Qt.PointingHandCursor)
        self.toggle_button.clicked.connect(self.toggle_compact)
        header_layout.addSpacing(4)
        header_layout.addWidget(self.toggle_button, 0, Qt.AlignHCenter)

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
        self._section_rows = [project_row]

        home_item = NavItem(0, "项目管理", "Projects", "folder-pen", parent=self)
        home_item.clicked.connect(self.step_selected.emit)
        home_wrapper = QWidget(self)
        home_layout = hbox(home_wrapper, margins=(12, 1, 12, 1))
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
        self._section_rows.append(section_row)

        for index in (1, 2, 3, 4):
            cn, en_title = STEP_TITLES.get(index, ("", ""))
            item = NavItem(index, cn, en_title, STEP_ICONS.get(index, "images"),
                           badge=str(index), parent=self)
            item.clicked.connect(self.step_selected.emit)
            wrapper = QWidget(self)
            wrapper_layout = hbox(wrapper, margins=(12, 1, 12, 1))
            wrapper_layout.addWidget(item)
            layout.addWidget(wrapper)
            self.items[index] = item

        docs_item = NavItem(5, "软件文档", "Documentation", "book-open", parent=self)
        docs_item.clicked.connect(self.step_selected.emit)
        docs_wrapper = QWidget(self)
        hbox(docs_wrapper, margins=(12, 4, 12, 1)).addWidget(docs_item)
        layout.addWidget(docs_wrapper)
        self.items[5] = docs_item
        layout.addStretch(1)

        footer = QFrame(self)
        footer.setObjectName("SidebarFooter")
        footer_layout = vbox(footer, margins=(14, 8, 14, 4), spacing=5)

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

        self.settings_button = _AnimatedToolButton(footer, rotate_deg=26.0)
        self.settings_button.setObjectName("SidebarControl")
        self.settings_button.setMinimumHeight(32)
        self.settings_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.settings_button.set_animated_icon("settings-2", "#D3F5FC", 18)
        settings_label = tr("系统设置")
        self.settings_button.setText(settings_label.replace("&", "&&"))
        self.settings_button.setToolTip(settings_label)
        self.settings_button.setAccessibleName(settings_label)
        self.settings_button.setCursor(Qt.PointingHandCursor)
        self.settings_button.clicked.connect(self.settings_clicked.emit)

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
        footer_layout.addWidget(self.settings_button)
        footer_layout.addWidget(version_row)
        layout.addWidget(footer)
        self._version_row = version_row
        self._sync_presentation()
        self.setFixedWidth(SIDEBAR_COMPACT_WIDTH if compact else width)

    def _get_sidebar_width(self) -> int:
        return self.width()

    def _set_sidebar_width(self, width: int) -> None:
        self.setFixedWidth(width)

    sidebarWidth = Property(int, _get_sidebar_width, _set_sidebar_width)

    def toggle_compact(self) -> None:
        self._animation.stop()
        self._compact = not self._compact
        self.compact_changed.emit(self._compact)
        target = SIDEBAR_COMPACT_WIDTH if self._compact else self._expanded_width
        if self._compact:
            self._sync_presentation()
        duration = min(220, self.style().styleHint(QStyle.SH_Widget_Animation_Duration))
        if not duration:
            self.setFixedWidth(target)
            self._sync_presentation()
            return
        self._animation.setDuration(duration)
        self._animation.setStartValue(self.width())
        self._animation.setEndValue(target)
        self._animation.start()

    def _sync_presentation(self) -> None:
        compact = self._compact
        self.brand.setVisible(not compact)
        self.subtitle.setVisible(not compact)
        self.logo.setVisible(True)
        logo_size = 44 if compact else 56
        if compact:
            self.toggle_button.setFixedSize(30, 28)
            self.toggle_button.setIconSize(QSize(17, 17))
        else:
            self.logo.setFixedSize(logo_size, logo_size)
            self.toggle_button.setFixedSize(34, 30)
            self.toggle_button.setIconSize(QSize(19, 19))
        self.logo.setFixedSize(logo_size, logo_size)
        self.logo.setPixmap(app_icon_pixmap(logo_size))
        self.env_label.setVisible(not compact)
        self._version_row.setVisible(not compact)
        for section in self._section_rows:
            section.setVisible(not compact)
        for item in self.items.values():
            item.set_compact(compact)
        self.settings_button.setToolButtonStyle(Qt.ToolButtonIconOnly if compact else Qt.ToolButtonTextBesideIcon)
        label = tr("展开侧栏") if compact else tr("收起侧栏")
        self.toggle_button.setToolTip(label)
        self.toggle_button.setAccessibleName(label)
        self.toggle_button.set_animated_icon("panel-left-open" if compact else "panel-left-close", "#B5E8F7", 19)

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
