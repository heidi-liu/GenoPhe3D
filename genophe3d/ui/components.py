"""可复用的界面组件（卡片、路径选择行、状态标签、图像卡片、色块、进度面板等）。"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Iterable, Sequence

from PySide6.QtCore import QEasingCurve, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap, QRegion
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.utils import human_size, shorten_path
from ..i18n import en, is_english, tr
from .icons import icon, pixmap, transformed_pixmap
from .imageutils import pixmap_for
from .theme import COLORS


# ---------------------------------------------------------------------------
# 基础容器与按钮
# ---------------------------------------------------------------------------

class PanelIsland(QWidget):
    """Clip the panel and its child widgets to a shared rounded outline."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rounded_mask_enabled = True

    def set_rounded_mask(self, enabled: bool) -> None:
        self._rounded_mask_enabled = bool(enabled)
        if self._rounded_mask_enabled:
            self._apply_rounded_mask()
        else:
            self.clearMask()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._apply_rounded_mask()

    def _apply_rounded_mask(self) -> None:
        if not self._rounded_mask_enabled:
            return
        # Build the rounded region from native ellipses and straight bands.
        # Converting a painter path to an integer polygon truncates its points
        # and produces visibly chunky corners on high-DPI displays.
        rect = self.rect()
        radius = min(20, rect.width() // 2, rect.height() // 2)
        if radius <= 0:
            self.clearMask()
            return
        region = QRegion(rect.adjusted(radius, 0, -radius, 0))
        region |= QRegion(rect.adjusted(0, radius, 0, -radius))
        diameter = radius * 2
        for x in (rect.left(), rect.right() - diameter + 1):
            for y in (rect.top(), rect.bottom() - diameter + 1):
                region |= QRegion(x, y, diameter, diameter, QRegion.Ellipse)
        self.setMask(region)


def vbox(parent: QWidget | None = None, margins: tuple[int, int, int, int] = (0, 0, 0, 0),
         spacing: int = 10) -> QVBoxLayout:
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def hbox(parent: QWidget | None = None, margins: tuple[int, int, int, int] = (0, 0, 0, 0),
         spacing: int = 10) -> QHBoxLayout:
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def stacked_label(
    text: str,
    parent: QWidget | None = None,
    primary_object: str = "FieldLabel",
    secondary_object: str = "FieldHint",
    align=Qt.AlignLeft | Qt.AlignVCenter,
) -> tuple[QWidget, QLabel, QLabel]:
    """中文一行 + 英文一行的文字块。

    中文界面下显示两行（英文作为小号副标题），英文界面下只显示一行英文，
    这样两种语言下的排版都保持一致。
    """
    holder = QWidget(parent)
    layout = QVBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)

    primary = ElidedLabel(tr(text), holder)
    primary.setObjectName(primary_object)
    primary.setAlignment(align)
    layout.addWidget(primary)

    secondary = ElidedLabel("" if is_english() else en(text), holder)
    secondary.setObjectName(secondary_object)
    secondary.setAlignment(align)
    secondary.setVisible(secondary.text() != "")
    layout.addWidget(secondary)
    return holder, primary, secondary


class ElidedLabel(QLabel):
    """按控件宽度自动加省略号的标签；``text()`` 仍返回完整文本。"""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__("", parent)
        self._full_text = ""
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - 与 QLabel 保持一致
        self._full_text = "" if text is None else str(text)
        self._apply_elide()

    def text(self) -> str:
        return self._full_text

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 接口
        # 用完整文本的宽度作为理想宽度，避免省略后越缩越小
        metrics = self.fontMetrics()
        return QSize(metrics.horizontalAdvance(self._full_text) + 2, super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 接口
        return QSize(36, super().minimumSizeHint().height())

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt 接口
        super().resizeEvent(event)
        self._apply_elide()

    def _apply_elide(self) -> None:
        width = self.width()
        if width <= 0:
            super().setText(self._full_text)
            return
        elided = self.fontMetrics().elidedText(self._full_text, Qt.ElideRight, width)
        super().setText(elided)
        if elided != self._full_text:
            self.setToolTip(self._full_text)


class AnimatedIconLabel(QLabel):
    """Icon label with smooth hover/press micro-animation."""

    def __init__(
        self,
        icon_name: str = "",
        size: int = 18,
        color: str | None = None,
        parent: QWidget | None = None,
        *,
        canvas_size: int | None = None,
        rotate_deg: float = 0.0,
    ) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._icon_size = size
        self._icon_color = color
        self._canvas_size = canvas_size if canvas_size is not None else size + 4
        self._rotate_deg = rotate_deg
        self._progress = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedSize(self._canvas_size, self._canvas_size)
        if icon_name:
            self._render()

    def set_icon(self, icon_name: str, color: str | None = None, size: int | None = None) -> None:
        self._icon_name = icon_name
        if color is not None:
            self._icon_color = color
        if size is not None:
            self._icon_size = size
        self._render()

    def _render(self) -> None:
        if not self._icon_name:
            self.setPixmap(QPixmap())
            return
        base = pixmap(self._icon_name, self._icon_size, self._icon_color)
        scale = 1.0 + 0.16 * self._progress
        angle = self._rotate_deg * self._progress
        self.setPixmap(
            transformed_pixmap(base, canvas_size=self._canvas_size, scale=scale, angle=angle)
        )

    def _on_anim(self, value: float) -> None:
        self._progress = float(value)
        self._render()

    def animate_to(self, target: float, duration: int = 140) -> None:
        if not self._icon_name:
            return
        self._anim.stop()
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._progress)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        super().enterEvent(event)
        self.animate_to(1.0, 150)

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)
        self.animate_to(0.0, 150)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.animate_to(-0.6, 80)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        super().mouseReleaseEvent(event)
        self.animate_to(1.0 if self.underMouse() else 0.0, 120)


class Card(QFrame):
    """白色圆角卡片，可选标题行（标题可带一枚图标）。"""

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        parent: QWidget | None = None,
        padding: tuple[int, int, int, int] = (18, 16, 18, 16),
        spacing: int = 12,
        icon: str = "",
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(*padding)
        outer.setSpacing(spacing)

        self.header = QWidget(self)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(10)

        self.icon_label = AnimatedIconLabel("", 18, COLORS.primary, self.header, canvas_size=22)
        self.set_icon(icon)

        # 标题：中文一行、英文一行（英文界面下只有一行）
        self.title_block, self.title_label, self.title_hint = stacked_label(
            title, self.header, "SectionTitle", "TitleHint"
        )
        # 标题块保持自身宽度不被压缩，空间不够时由副标题省略
        self.title_block.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)
        self.subtitle_label = ElidedLabel(tr(subtitle), self.header)
        self.subtitle_label.setObjectName("HintText")
        # 副标题吃掉剩余宽度（过长时自己省略），标题块与右侧按钮保持原位
        self.subtitle_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.subtitle_label.setVisible(bool(subtitle))

        header_layout.addWidget(self.icon_label)
        header_layout.addWidget(self.title_block)
        header_layout.addWidget(self.subtitle_label)
        self.header_extra = QWidget(self.header)
        self.header_extra_layout = QHBoxLayout(self.header_extra)
        self.header_extra_layout.setContentsMargins(0, 0, 0, 0)
        self.header_extra_layout.setSpacing(8)
        header_layout.addWidget(self.header_extra)

        self.header.setVisible(bool(title or subtitle))
        outer.addWidget(self.header)

        self.body = QWidget(self)
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(spacing)
        outer.addWidget(self.body)

    def set_icon(self, name: str) -> None:
        """设置（或清除）标题前的图标。"""
        self._icon_name = name
        self.icon_label.setVisible(bool(name))
        self.icon_label.set_icon(name, COLORS.primary, 18)

    def add_widget(self, widget: QWidget) -> None:
        self.body_layout.addWidget(widget)

    def add_layout(self, layout) -> None:
        self.body_layout.addLayout(layout)

    def add_stretch(self) -> None:
        self.body_layout.addStretch(1)

    def add_header_widget(self, widget: QWidget) -> None:
        self.header_extra_layout.addWidget(widget)


class Divider(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Divider")
        self.setFixedHeight(1)


class CollapsibleCard(Card):
    """输入卡：结果就绪后可收成一行摘要，把高度让给结果区。

    参考设计里“结果”才是主角，输入参数只占一条窄带。收起的卡片仍然
    保留标题、摘要和展开按钮，用户随时可以展开修改参数。
    """

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        parent: QWidget | None = None,
        **kwargs,
    ) -> None:
        super().__init__(title, subtitle, parent, **kwargs)
        self._collapsed = False

        self._summary_label = QLabel("", self.header)
        self._summary_label.setObjectName("HintText")
        self._summary_label.setVisible(False)
        self.add_header_widget(self._summary_label)

        self._toggle_button = ghost_button(tr("收起输入"), "chevron-down")
        self._toggle_button.setToolTip(tr("收起输入区，把空间留给结果；再次点击可展开修改。"))
        self._toggle_button.clicked.connect(self._on_toggle_clicked)
        self.add_header_widget(self._toggle_button)

    # ------------------------------------------------------------------
    @property
    def toggle_button(self) -> QPushButton:
        return self._toggle_button

    def collapsed(self) -> bool:
        return self._collapsed

    def set_summary(self, text: str) -> None:
        self._summary_label.setText(text)
        self._summary_label.setVisible(self._collapsed and bool(text))

    def set_collapsed(self, collapsed: bool) -> None:
        collapsed = bool(collapsed)
        self._collapsed = collapsed
        self.body.setVisible(not collapsed)
        self._summary_label.setVisible(collapsed and bool(self._summary_label.text()))
        self._toggle_button.setChecked(collapsed)
        self._toggle_button.setText(tr("展开输入") if collapsed else tr("收起输入"))
        self._toggle_button.setIcon(
            icon("chevron-right" if collapsed else "chevron-down", COLORS.text_muted, 15)
        )

    def _on_toggle_clicked(self) -> None:
        self.set_collapsed(not self._collapsed)


_ROTATE_ON_HOVER = {
    "refresh": 28.0,
    "refresh-cw": 28.0,
    "refresh-ccw": -28.0,
    "settings": 24.0,
    "settings-2": 24.0,
    "sparkles": 12.0,
}


class AnimatedIconButton(QPushButton):
    """Push button whose icon scales/rotates smoothly on hover and press."""

    def __init__(
        self,
        text: str,
        icon_name: str | None = None,
        icon_color: str | None = None,
        icon_size: int = 16,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._icon_name = icon_name
        self._icon_color = icon_color
        self._icon_size = icon_size
        self._canvas_size = icon_size + 4
        self._scale = 1.0
        self._angle = 0.0
        self._target_angle = _ROTATE_ON_HOVER.get(icon_name or "", 0.0)
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        if icon_name:
            self.setIconSize(QSize(self._canvas_size, self._canvas_size))
            self._render_icon()

    def set_animated_icon(self, icon_name: str, color: str | None = None, size: int | None = None) -> None:
        self._icon_name = icon_name
        if color is not None:
            self._icon_color = color
        if size is not None:
            self._icon_size = size
            self._canvas_size = size + 4
            self.setIconSize(QSize(self._canvas_size, self._canvas_size))
        self._target_angle = _ROTATE_ON_HOVER.get(icon_name, 0.0)
        self._render_icon()

    def _render_icon(self) -> None:
        if not self._icon_name:
            return
        base = pixmap(self._icon_name, size=self._icon_size, color=self._icon_color)
        super().setIcon(
            QIcon(
                transformed_pixmap(
                    base,
                    canvas_size=self._canvas_size,
                    scale=self._scale,
                    angle=self._angle,
                )
            )
        )

    def _on_anim_value(self, progress: float) -> None:
        self._scale = 1.0 + 0.14 * progress
        self._angle = self._target_angle * progress
        self._render_icon()

    def _animate_to(self, target_progress: float, duration: int = 140) -> None:
        if not self._icon_name or not self.isEnabled():
            return
        start = (self._scale - 1.0) / 0.14
        self._anim.stop()
        self._anim.setDuration(duration)
        self._anim.setStartValue(start)
        self._anim.setEndValue(target_progress)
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


def primary_button(text: str, icon_name: str | None = None) -> QPushButton:
    """主按钮，使用高对比度玻璃图标。"""
    button = AnimatedIconButton(tr(text), icon_name, "#FFFFFF", 19)
    button.setObjectName("Primary")
    button.setCursor(Qt.PointingHandCursor)
    return button


def secondary_button(text: str, icon_name: str | None = None) -> QPushButton:
    button = AnimatedIconButton(tr(text), icon_name, COLORS.primary, 16)
    button.setObjectName("Secondary")
    button.setCursor(Qt.PointingHandCursor)
    return button


def ghost_button(text: str, icon_name: str | None = None) -> QPushButton:
    button = AnimatedIconButton(tr(text), icon_name, COLORS.accent, 15)
    button.setObjectName("Ghost")
    button.setCursor(Qt.PointingHandCursor)
    return button


def collapse_button(text: str, expanded: bool = False) -> QPushButton:
    button = AnimatedIconButton(
        tr(text), "chevron-down" if expanded else "chevron-right", COLORS.text_muted, 15
    )
    button.setObjectName("Collapse")
    button.setCursor(Qt.PointingHandCursor)
    button.setCheckable(True)
    button.setChecked(expanded)
    return button


class StatusPill(QFrame):
    """状态标签（图标 + 文本）：ok / warn / error / info / idle。"""

    def __init__(self, text: str = "", state: str = "idle", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatusPill")
        layout = hbox(self, margins=(10, 3, 10, 3), spacing=6)
        self._icon = AnimatedIconLabel("", 14, COLORS.text_muted, self, canvas_size=18)
        self._text = QLabel(text, self)
        layout.addWidget(self._icon)
        layout.addWidget(self._text)
        self.set_state(state, text)

    def text(self) -> str:
        return self._text.text()

    def set_alignment(self, alignment) -> None:
        self._text.setAlignment(alignment)

    def setText(self, value: str) -> None:  # noqa: N802 - 与 QLabel 保持一致
        self._text.setText(value)
        self.setVisible(bool(value))

    def set_state(self, state: str, text: str | None = None) -> None:
        if text is not None:
            self.setText(text)
        self.setProperty("state", state)
        self._icon.setProperty("state", state)
        for widget in (self, self._text, self._icon):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        icon_name = {
            "ok": "circle-check",
            "warn": "triangle-alert",
            "error": "circle-alert",
            "info": "info",
        }.get(state)
        if icon_name and self.text():
            self._icon.set_icon(icon_name, self._color_for(state), 14)
        else:
            self._icon.set_icon("", self._color_for(state), 14)
        self._icon.setVisible(bool(icon_name) and bool(self.text()))
        self.setVisible(bool(self.text()))

    @staticmethod
    def _color_for(state: str) -> str:
        return {
            "ok": COLORS.success,
            "warn": COLORS.warning,
            "error": COLORS.danger,
            "info": COLORS.primary,
        }.get(state, COLORS.text_muted)


class Banner(QFrame):
    """整行提示条：状态图标 + 文本。"""

    #: 状态 → 图标名称
    ICONS = {
        "info": "info",
        "ok": "circle-check",
        "warn": "triangle-alert",
        "error": "circle-alert",
    }

    def __init__(self, text: str = "", state: str = "info", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Banner")
        layout = hbox(self, margins=(12, 9, 14, 9), spacing=9)
        self._icon = QLabel(self)
        self._icon.setFixedSize(16, 16)
        self._icon.setAlignment(Qt.AlignCenter)
        self._text = QLabel(text, self)
        self._text.setObjectName("BannerText")
        self._text.setWordWrap(True)
        layout.addWidget(self._icon, 0, Qt.AlignTop)
        layout.addWidget(self._text, 1)
        self.set_state(state, text)

    # 与 QLabel 保持一致的常用接口，调用点无需改动
    def text(self) -> str:
        return self._text.text()

    def setText(self, value: str) -> None:  # noqa: N802 - 与 QLabel 保持一致
        self._text.setText(value)
        self.setVisible(bool(value))

    def setWordWrap(self, wrap: bool) -> None:  # noqa: N802 - 与 QLabel 保持一致
        self._text.setWordWrap(wrap)

    def set_state(self, state: str, text: str | None = None) -> None:
        if text is not None:
            self.setText(text)
        self.setProperty("state", state)
        self._text.setProperty("state", state)
        for widget in (self, self._text):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self._icon.setPixmap(pixmap(self.ICONS.get(state, "info"), 16, self._color_for(state)))
        self.setVisible(bool(self.text()))

    @staticmethod
    def _color_for(state: str) -> str:
        return {
            "ok": COLORS.success,
            "warn": COLORS.warning,
            "error": COLORS.danger,
        }.get(state, COLORS.primary)


# ---------------------------------------------------------------------------
# 路径选择行
# ---------------------------------------------------------------------------


class FieldRow(QWidget):
    """标签 + 路径输入框 + 状态 + 选择/重置按钮。"""

    changed = Signal(str)
    #: 用户真的动手选了文件 / 恢复默认时发出（界面自动填充不会发）
    user_edited = Signal(str)

    def __init__(
        self,
        title: str,
        parent: QWidget | None = None,
        dialog: str = "open_file",
        file_filter: str = "所有文件 (*)",
        placeholder: str = "尚未选择",
        label_width: int | None = None,
        tooltip: str = "",
        allow_reset: bool = False,
        button_text: str = "选择",
        icon: str = "",
    ) -> None:
        super().__init__(parent)
        self._dialog = dialog
        self._filter = file_filter
        self._value = ""
        self._default_value = ""
        # 英文标签更长，默认留出更宽的标签列（实际最长英文标签约 164px）
        if label_width is None:
            label_width = 176 if is_english() else 148

        layout = hbox(self, spacing=12)

        self.icon_label = AnimatedIconLabel(icon, 16, COLORS.text_faint, self, canvas_size=20)

        self.label_block, self.label, self.label_hint = stacked_label(
            title, self, "FieldLabel", "FieldHint", Qt.AlignLeft | Qt.AlignVCenter
        )
        self.label_block.setFixedWidth(label_width)
        if tooltip:
            self.label.setToolTip(tr(tooltip))
            self.label_hint.setToolTip(tr(tooltip))

        self.field = QLineEdit(self)
        self.field.setObjectName("PathField")
        self.field.setReadOnly(True)
        self.field.setPlaceholderText(tr(placeholder))
        # 路径框可以压窄（显示时会自动省略中间部分），不跟着窗口一起把整页撑宽
        self.field.setMinimumWidth(150)
        if tooltip:
            self.field.setToolTip(tr(tooltip))

        self.status = StatusPill("", "idle", self)
        self.status.setMinimumWidth(112)
        self.status.set_alignment(Qt.AlignCenter)
        self.status.setVisible(False)

        self.choose_button = secondary_button(button_text, "folder")
        self.choose_button.setToolTip(tr("选择{title}").format(title=tr(title)))
        self.choose_button.clicked.connect(self._choose)

        layout.addWidget(self.icon_label)
        layout.addWidget(self.label_block)
        layout.addWidget(self.field, 1)
        layout.addWidget(self.status)

        self.extra_buttons: list[QPushButton] = []
        self.reset_button: QPushButton | None = None
        if allow_reset:
            self.reset_button = ghost_button(tr("恢复默认"), "refresh-ccw")
            self.reset_button.clicked.connect(self._reset)
            self.reset_button.setVisible(False)
            self.extra_buttons.append(self.reset_button)
            layout.addWidget(self.reset_button)

        layout.addWidget(self.choose_button)

    # ------------------------------------------------------------------
    def add_button(self, button: QPushButton) -> None:
        self.layout().addWidget(button)
        self.extra_buttons.append(button)

    def set_default(self, value: str) -> None:
        self._default_value = str(value or "")
        if self.reset_button is not None:
            self.reset_button.setVisible(bool(self._default_value) and self._value != self._default_value)

    def value(self) -> str:
        return self._value

    def set_field_width(self, width: int) -> None:
        self.field.setFixedWidth(width)

    def set_value(self, value: str | Path | None, state: str | None = None,
                  status_text: str | None = None) -> None:
        text = "" if value is None else str(value)
        self._value = text
        self.field.setText(shorten_path(text, 72) if text else "")
        # setText 会把光标放到末尾、把长路径滚到中间；回到开头更易读
        self.field.setCursorPosition(0)
        self.field.setToolTip(text)
        self._mark_missing(False)
        if state:
            self.status.set_state(state, status_text)
            self.status.setVisible(True)
        else:
            self.status.setVisible(False)
        if self.reset_button is not None:
            self.reset_button.setVisible(bool(self._default_value) and text != self._default_value)

    def validate(self, validator: Callable[[str], tuple[str, str]]) -> None:
        """用回调刷新状态标签；回调返回 (state, text)。"""
        if not self._value:
            self.status.setVisible(False)
            self._mark_missing(False)
            return
        state, text = validator(self._value)
        self.status.set_state(state, text)
        self.status.setVisible(True)
        self._mark_missing(state == "error")

    def _mark_missing(self, missing: bool) -> None:
        self.field.setProperty("missing", "true" if missing else "false")
        self.field.style().unpolish(self.field)
        self.field.style().polish(self.field)

    def _choose(self) -> None:
        current = self._value
        start = str(Path(current).parent) if current and Path(current).parent.exists() else ""
        caption = tr("选择{title}").format(title=self.label.text())
        if self._dialog == "dir":
            chosen = QFileDialog.getExistingDirectory(self, caption, start)
        elif self._dialog == "save":
            chosen, _ = QFileDialog.getSaveFileName(
                self, caption, current or start, tr(self._filter)
            )
        else:
            chosen, _ = QFileDialog.getOpenFileName(
                self, caption, start, tr(self._filter)
            )
        if chosen:
            self.set_value(chosen)
            self.changed.emit(chosen)
            self.user_edited.emit(chosen)

    def _reset(self) -> None:
        if self._default_value:
            self.set_value(self._default_value)
            self.changed.emit(self._default_value)
            self.user_edited.emit(self._default_value)


# ---------------------------------------------------------------------------
# 图像、色块与占比条
# ---------------------------------------------------------------------------


class ImagePreviewDialog(QDialog):
    """图片放大预览（支持缩放与另存为）。"""

    def __init__(self, path: str | Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"查看图片 — {Path(path).name}")
        self.resize(1000, 740)
        self._source = QPixmap(str(path))
        self._scale = 1.0

        layout = vbox(self, margins=(14, 14, 14, 14), spacing=10)
        container = QScrollArea(self)
        container.setWidgetResizable(True)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setPixmap(self._source)
        container.setWidget(self.image)
        layout.addWidget(container, 1)

        footer = QWidget(self)
        footer_layout = hbox(footer, spacing=8)
        try:
            size_text = human_size(Path(path).stat().st_size)
        except OSError:
            size_text = "—"
        info = QLabel(
            f"{Path(path).name} · {self._source.width()}×{self._source.height()} px · {size_text}",
            footer,
        )
        info.setObjectName("FaintText")
        zoom_in = secondary_button("放大", "zoom-in")
        zoom_out = secondary_button("缩小", "zoom-out")
        fit = secondary_button("适应窗口", "maximize-2")
        save = secondary_button("另存为", "download")
        close = secondary_button("关闭", "x")
        footer_layout.addWidget(info, 1)
        for button in (zoom_in, zoom_out, fit, save, close):
            footer_layout.addWidget(button)
        layout.addWidget(footer)

        zoom_in.clicked.connect(lambda: self._zoom(1.25))
        zoom_out.clicked.connect(lambda: self._zoom(0.8))
        fit.clicked.connect(self._fit)
        close.clicked.connect(self.accept)
        save.clicked.connect(self._save)
        self._fit()

    def _zoom(self, factor: float) -> None:
        self._scale = max(0.05, min(8.0, self._scale * factor))
        self._apply()

    def _fit(self) -> None:
        if self._source.isNull():
            return
        available = self.size()
        ratio = min(
            (available.width() - 70) / self._source.width(),
            (available.height() - 130) / self._source.height(),
        )
        self._scale = max(0.05, min(1.0, ratio))
        self._apply()

    def _apply(self) -> None:
        if self._source.isNull():
            return
        target = self._source.size() * self._scale
        self.image.setPixmap(self._source.scaled(target, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _save(self) -> None:
        target, _ = QFileDialog.getSaveFileName(
            self, "另存为", str(Path.home() / "figure.png"), "PNG (*.png);;PDF (*.pdf)"
        )
        if target:
            self._source.save(target)


class ScaledImage(QLabel):
    """按可用空间缩放显示的图片标签。

    普通 QLabel 会把 pixmap 尺寸当作最小尺寸，导致布局被图片撑开；
    这里固定一个较小的高度/宽度最小值，由 resizeEvent 重新缩放图片。
    """

    def __init__(self, parent: QWidget | None = None, min_height: int = 180,
                 min_width: int = 80) -> None:
        super().__init__(parent)
        self._min_height = min_height
        self._min_width = min_width
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumWidth(min_width)
        self.setMinimumHeight(min_height)
        self.setWordWrap(True)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt 接口
        return QSize(self._min_width, self._min_height)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt 接口
        return QSize(max(160, self._min_width), self._min_height)


class ImageTile(QFrame):
    """标题（可带图标）+ 图像 + 说明；双击放大。"""

    def __init__(
        self,
        title: str,
        parent: QWidget | None = None,
        image_height: int = 190,
        caption: str = "",
        trim: bool = True,
        icon: str = "",
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SubCard")
        self._pixmap: QPixmap | None = None
        self._path: Path | None = None
        self._trim = trim

        layout = vbox(self, margins=(10, 10, 10, 10), spacing=8)

        title_row = QWidget(self)
        title_layout = hbox(title_row, spacing=6)
        self.title_icon = AnimatedIconLabel(icon, 15, COLORS.primary, title_row, canvas_size=19)
        self.title_icon.setVisible(bool(icon))
        self.title_block, self.title, self.title_hint = stacked_label(
            title, title_row, "ImageTitle", "TitleHint", Qt.AlignHCenter
        )
        title_layout.addStretch(1)
        title_layout.addWidget(self.title_icon)
        title_layout.addWidget(self.title_block)
        title_layout.addStretch(1)

        self.image = ScaledImage(min_height=image_height)
        self.image.setCursor(Qt.PointingHandCursor)
        self.image.setStyleSheet(
            f"background: #FAFCFD; border: 1px dashed {COLORS.border_strong};"
            f"border-radius: 8px; color: {COLORS.text_faint};"
        )
        self.image.setText(tr("暂无结果"))

        self.caption = QLabel(caption)
        self.caption.setObjectName("ImageCaption")
        self.caption.setAlignment(Qt.AlignHCenter)
        self.caption.setWordWrap(True)
        self.caption.setMinimumWidth(60)
        self.caption.setVisible(bool(caption))

        layout.addWidget(title_row)
        layout.addWidget(self.image, 1)
        layout.addWidget(self.caption)

    def set_image(self, path: str | Path | None) -> None:
        self._path = Path(path) if path else None
        if not self._path or not self._path.exists():
            self._pixmap = None
            self.image.setPixmap(QPixmap())
            self.image.setText(tr("暂无结果"))
            return
        loaded = pixmap_for(self._path, trim=self._trim)
        if loaded.isNull():
            self._pixmap = None
            self.image.setPixmap(QPixmap())
            self.image.setText(tr("无法读取图片"))
            return
        self._pixmap = loaded
        self.image.setText("")
        self.image.setStyleSheet(
            f"background: #FFFFFF; border: 1px solid {COLORS.border}; border-radius: 8px;"
        )
        self._rescale()

    def set_caption(self, text: str) -> None:
        self.caption.setText(text)
        self.caption.setVisible(bool(text))

    def _rescale(self) -> None:
        if not self._pixmap:
            return
        area = self.image.size()
        target = QSize(max(40, area.width() - 8), max(40, area.height() - 8))
        self.image.setPixmap(self._pixmap.scaled(target, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):  # noqa: N802 - Qt 接口
        super().resizeEvent(event)
        self._rescale()

    def mouseDoubleClickEvent(self, event):  # noqa: N802 - Qt 接口
        if self._path and self._path.exists():
            ImagePreviewDialog(self._path, self).exec()
        super().mouseDoubleClickEvent(event)


class ColorChip(QLabel):
    """代表颜色色块。"""

    def __init__(self, hex_color: str = "", parent: QWidget | None = None, height: int = 56) -> None:
        super().__init__(parent)
        self.setObjectName("ColorChip")
        self.setFixedHeight(height)
        self.setMinimumWidth(80)
        self.setAlignment(Qt.AlignCenter)
        self.set_hex(hex_color)

    def set_hex(self, hex_color: str) -> None:
        color = (hex_color or "").strip()
        if not color or color.lower() == "nan":
            self.setStyleSheet(
                f"background: #F5F7F9; border: 1px dashed {COLORS.border_strong};"
                f"border-radius: 8px; color: {COLORS.text_faint};"
            )
            self.setText("—")
            return
        if not color.startswith("#"):
            color = "#" + color
        self.setStyleSheet(
            f"background: {color}; border: 1px solid {COLORS.border_strong}; border-radius: 8px;"
        )
        self.setText("")


class RegionTile(QFrame):
    """分割结果 + 代表颜色 + 面积占比的一列展示。"""

    def __init__(self, title: str, parent: QWidget | None = None, image_height: int = 210) -> None:
        super().__init__(parent)
        self.setObjectName("SubCard")
        self._pixmap: QPixmap | None = None

        layout = vbox(self, margins=(10, 10, 10, 10), spacing=8)

        self.title_block, self.title, self.title_hint = stacked_label(
            title, self, "ImageTitle", "TitleHint", Qt.AlignHCenter
        )

        self.image = ScaledImage(min_height=image_height)
        self.image.setStyleSheet(
            f"background: #FAFCFD; border: 1px dashed {COLORS.border_strong};"
            f"border-radius: 8px; color: {COLORS.text_faint};"
        )
        self.image.setText(tr("暂无结果"))

        self.chip = ColorChip()
        self.hex_label = QLabel("—")
        self.hex_label.setObjectName("HexCaption")
        self.hex_label.setAlignment(Qt.AlignHCenter)
        self.hex_label.setMinimumWidth(60)
        self.detail_label = QLabel("")
        self.detail_label.setObjectName("ImageCaption")
        self.detail_label.setAlignment(Qt.AlignHCenter)
        self.detail_label.setWordWrap(True)
        self.detail_label.setMinimumWidth(60)

        layout.addWidget(self.title_block)
        layout.addWidget(self.image, 1)
        layout.addWidget(self.chip)
        layout.addWidget(self.hex_label)
        layout.addWidget(self.detail_label)

    def set_image(self, path: str | Path | None) -> None:
        if not path or not Path(path).exists():
            self._pixmap = None
            self.image.setPixmap(QPixmap())
            self.image.setText(tr("暂无结果"))
            return
        loaded = pixmap_for(path, trim=True)
        if loaded.isNull():
            self._pixmap = None
            self.image.setPixmap(QPixmap())
            self.image.setText(tr("无法读取图片"))
            return
        self._pixmap = loaded
        self.image.setText("")
        self.image.setStyleSheet(
            f"background: #FFFFFF; border: 1px solid {COLORS.border}; border-radius: 8px;"
        )
        self._rescale()

    def set_color(self, hex_color: str) -> None:
        self.chip.set_hex(hex_color)
        text = (hex_color or "").strip()
        self.hex_label.setText(text.upper() if text.startswith("#") else text)

    def set_detail(self, text: str) -> None:
        self.detail_label.setText(text)
        self.detail_label.setVisible(bool(text))

    def _rescale(self) -> None:
        if not self._pixmap:
            return
        area = self.image.size()
        target = QSize(max(40, area.width() - 8), max(40, area.height() - 8))
        self.image.setPixmap(self._pixmap.scaled(target, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._rescale()


class AreaShareBar(QWidget):
    """深色斑纹 / 非斑纹占比条。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(70)
        self._left_label = "深色斑纹"
        self._right_label = "非斑纹"
        self._left_value = 0.0
        self._right_value = 0.0
        self._left_color = QColor("#2A180B")
        self._right_color = QColor("#C9C6B7")

    def set_values(self, left_label: str, left: float, left_color: str,
                   right_label: str, right: float, right_color: str) -> None:
        self._left_label = left_label
        self._left_value = float(left or 0.0)
        self._right_label = right_label
        self._right_value = float(right or 0.0)
        self._left_color = QColor(left_color or "#2A180B")
        self._right_color = QColor(right_color or "#C9C6B7")
        self.update()

    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        width = max(1, self.width())
        total = max(1e-6, self._left_value + self._right_value)
        left_ratio = self._left_value / total
        bar_top = 32
        bar_height = 16
        radius = bar_height / 2

        painter.setPen(Qt.NoPen)
        painter.setBrush(self._left_color)
        left_width = width * left_ratio
        left_path = QPainterPath()
        left_path.addRoundedRect(0, bar_top, max(left_width, 1.0), bar_height, radius, radius)
        painter.drawPath(left_path)

        painter.setBrush(self._right_color)
        right_path = QPainterPath()
        right_path.addRoundedRect(left_width, bar_top, max(width - left_width, 1.0), bar_height, radius, radius)
        painter.drawPath(right_path)

        font = QFont(self.font())
        font.setPointSizeF(max(10.0, font.pointSizeF()))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(COLORS.text))
        painter.drawText(0, 0, width // 2, bar_top - 8, Qt.AlignLeft | Qt.AlignVCenter,
                         f"{self._left_label}  {self._left_value:.2f}%")
        painter.drawText(width // 2, 0, width - width // 2, bar_top - 8, Qt.AlignRight | Qt.AlignVCenter,
                         f"{self._right_label}  {self._right_value:.2f}%")
        painter.end()


# ---------------------------------------------------------------------------
# 表格
# ---------------------------------------------------------------------------


class DataTable(QTableWidget):
    """只读表格，统一视觉风格。"""

    def __init__(self, headers: Sequence[str], parent: QWidget | None = None) -> None:
        super().__init__(0, len(headers), parent)
        self.setHorizontalHeaderLabels([tr(str(header)) for header in headers])
        self.verticalHeader().setVisible(False)
        self.setShowGrid(False)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWordWrap(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.horizontalHeader().setHighlightSections(False)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(320)

    def set_rows(self, rows: Iterable[Sequence[object]], row_height: int = 34) -> None:
        self.setRowCount(0)
        for row in rows:
            index = self.rowCount()
            self.insertRow(index)
            for column, value in enumerate(row):
                item = QTableWidgetItem("" if value is None else str(value))
                item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.setItem(index, column, item)
            self.setRowHeight(index, row_height)
        self.setFixedHeight(min(620, 42 + row_height * max(1, self.rowCount())))

    def set_column_widths(self, widths: Sequence[int]) -> None:
        header = self.horizontalHeader()
        for index, width in enumerate(widths):
            if index >= self.columnCount():
                break
            if width <= 0:
                header.setSectionResizeMode(index, QHeaderView.Stretch)
            else:
                header.setSectionResizeMode(index, QHeaderView.Fixed)
                self.setColumnWidth(index, width)

    def set_alignment(self, column: int, alignment) -> None:
        for row in range(self.rowCount()):
            item = self.item(row, column)
            if item:
                item.setTextAlignment(alignment)


def format_duration(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    if seconds < 60:
        return f"{seconds:.0f} 秒"
    minutes, sec = divmod(int(seconds), 60)
    if minutes < 60:
        return f"{minutes} 分 {sec:02d} 秒"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} 小时 {minutes:02d} 分"


# ---------------------------------------------------------------------------
# 进度卡片
# ---------------------------------------------------------------------------


class ProgressCard(Card):
    """运行中的进度卡片：阶段、进度条、计数、耗时与剩余时间、取消按钮。"""

    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("", parent=parent, padding=(16, 14, 16, 14), spacing=10)
        header = QWidget(self)
        header_layout = hbox(header, spacing=10)
        self.spinner = QLabel(header)
        self.spinner.setPixmap(pixmap("activity", 18, COLORS.primary))
        self.stage_label = QLabel(tr("准备中…"), header)
        self.stage_label.setObjectName("SectionTitle")
        self.percent_label = QLabel(tr("等待开始"), header)
        self.percent_label.setObjectName("HintText")
        header_layout.addWidget(self.spinner)
        header_layout.addWidget(self.stage_label)
        header_layout.addStretch(1)
        header_layout.addWidget(self.percent_label)
        self.body_layout.addWidget(header)

        self.bar = QProgressBar(self)
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 100)
        self.bar.setFixedHeight(10)
        self.body_layout.addWidget(self.bar)

        footer = QWidget(self)
        footer_layout = hbox(footer, spacing=18)
        self.metrics: dict[str, QLabel] = {}
        caption_icons = {"elapsed": "clock", "remaining": "timer"}
        for key, caption_text in (("detail", ""), ("elapsed", "已用"), ("remaining", "预计剩余")):
            item = QWidget(footer)
            item_layout = hbox(item, spacing=6)
            caption_icon = QLabel(item)
            caption_icon.setFixedSize(13, 13)
            caption_icon.setAlignment(Qt.AlignCenter)
            name = caption_icons.get(key, "")
            caption_icon.setPixmap(pixmap(name, 13, COLORS.text_faint) if name else QPixmap())
            caption_icon.setVisible(bool(name))
            caption = QLabel(tr(caption_text), item)
            caption.setObjectName("FaintText")
            value = QLabel("—", item)
            value.setObjectName("ImageCaption")
            item_layout.addWidget(caption_icon)
            item_layout.addWidget(caption)
            item_layout.addWidget(value)
            footer_layout.addWidget(item)
            self.metrics[key] = value
        footer_layout.addStretch(1)
        self.cancel_button = secondary_button("取消任务", "close")
        self.cancel_button.clicked.connect(self.cancel_requested.emit)
        footer_layout.addWidget(self.cancel_button)
        self.body_layout.addWidget(footer)

        self._started = time.monotonic()
        self._fraction: float | None = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._tick)
        self._phase = 0

    # ------------------------------------------------------------------
    def start(self) -> None:
        self._started = time.monotonic()
        self._fraction = 0.0
        self.set_busy(False)
        self.bar.setValue(0)
        self.set_metric("detail", "")
        self.set_metric("remaining", "")
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def set_stage(self, text: str) -> None:
        self.stage_label.setText(text)

    def set_busy(self, busy: bool) -> None:
        if busy:
            self.bar.setRange(0, 0)
            self.percent_label.setText(tr("进行中"))
            self._fraction = None
        else:
            self.bar.setRange(0, 100)

    def set_progress(self, current: float, total: float, message: str = "") -> None:
        if total and total > 0:
            fraction = max(0.0, min(1.0, float(current) / float(total)))
            self._fraction = fraction
            if self.bar.maximum() == 0:
                self.bar.setRange(0, 100)
            self.bar.setValue(int(round(fraction * 100)))
            self.percent_label.setText(f"{fraction * 100:.0f}%")
        if message:
            self.stage_label.setText(message)

    def set_metric(self, key: str, text: str) -> None:
        label = self.metrics.get(key)
        if label is not None:
            label.setText(text or "—")
            label.setVisible(bool(text))

    def _tick(self) -> None:
        elapsed = time.monotonic() - self._started
        self.metrics["elapsed"].setText(format_duration(elapsed))
        self.metrics["elapsed"].setVisible(True)
        if self._fraction and self._fraction > 0.02:
            remaining = elapsed * (1 - self._fraction) / self._fraction
            self.metrics["remaining"].setText(format_duration(remaining))
            self.metrics["remaining"].setVisible(True)
        self._phase = (self._phase + 1) % 4
        dots = "·" * (self._phase + 1)
        self.spinner.setToolTip(f"任务运行中{dots}")


# ---------------------------------------------------------------------------
# 日志面板
# ---------------------------------------------------------------------------


class LogView(QWidget):
    """运行日志面板。"""

    #: 面板总高度（含标题行）。日志是辅助信息，固定成一个紧凑抽屉，
    #: 避免抢占结果区的高度。
    PANEL_HEIGHT = 232

    #: 按内容给日志行着色（关键字 → 颜色），便于一眼看出报错与阶段
    LINE_STYLES = (
        (("traceback", "error", "错误", "失败", "exception", "cannot", "no such"),
         "#F3A9A9", True),
        (("warning", "warn", "警告", "deprecat"), "#F4D08A", False),
        (("[数据]", "[环境检测]", "[界面]"), "#9FD3DB", False),
        (("——", "==="), "#FFFFFF", True),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("LogPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(self.PANEL_HEIGHT)
        layout = vbox(self, margins=(14, 10, 14, 12), spacing=8)
        header = QWidget(self)
        header_layout = hbox(header, spacing=8)
        title_icon = AnimatedIconLabel("terminal", 16, COLORS.primary, header, canvas_size=20)
        title = QLabel(tr("运行日志"), header)
        title.setObjectName("SectionTitle")
        self.path_label = QLabel("", header)
        self.path_label.setObjectName("FaintText")
        self.line_hint = QLabel("", header)
        self.line_hint.setObjectName("FaintText")
        self.copy_button = ghost_button("复制全部", "copy")
        self.clear_button = ghost_button("清空", "close")
        self.copy_button.setToolTip(tr("把全部日志复制到剪贴板"))
        self.clear_button.setToolTip(tr("清空当前日志显示（不影响已保存的结果）"))
        header_layout.addWidget(title_icon)
        header_layout.addWidget(title)
        header_layout.addWidget(self.path_label, 1)
        header_layout.addWidget(self.line_hint)
        header_layout.addWidget(self.copy_button)
        header_layout.addWidget(self.clear_button)

        self.view = QPlainTextEdit(self)
        self.view.setObjectName("LogView")
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(6000)
        self.view.setMinimumHeight(120)
        self.view.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.view.document().setDocumentMargin(10)
        self._lines = 0

        layout.addWidget(header)
        layout.addWidget(self.view, 1)

        self.copy_button.clicked.connect(self._copy_all)
        self.clear_button.clicked.connect(self.clear)

    def append(self, text: str) -> None:
        body = text.rstrip()
        self.view.appendHtml(self._format_line(body))
        self._lines += 1
        self.line_hint.setText(tr("{count} 行").format(count=self._lines))
        scrollbar = self.view.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def clear(self) -> None:
        self.view.clear()
        self._lines = 0
        self.line_hint.setText("")

    @classmethod
    def _format_line(cls, text: str) -> str:
        """把一行日志转成带颜色的 HTML（关键错误/警告一眼可见）。"""
        from html import escape

        lowered = text.lower()
        color, strong = "#CFE3E8", False
        for keywords, line_color, bold in cls.LINE_STYLES:
            if any(keyword in lowered for keyword in keywords):
                color, strong = line_color, bold
                break
        weight = " font-weight:600;" if strong else ""
        return (
            f'<span style="color:{color}; white-space:pre;{weight}">'
            f"{escape(text) or '&nbsp;'}</span>"
        )

    def _copy_all(self) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(self.view.toPlainText())


# ---------------------------------------------------------------------------
# 样本选择与指标块
# ---------------------------------------------------------------------------


class SampleSelector(QWidget):
    """"当前样本"下拉选择行。"""

    changed = Signal(str)

    def __init__(self, title: str = "当前样本", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = hbox(self, spacing=10)
        icon_label = QLabel(self)
        icon_label.setFixedSize(16, 16)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setPixmap(pixmap("circle-user", 16, COLORS.text_faint))
        self.label = QLabel(tr(title))
        self.label.setObjectName("FieldLabel")
        self.combo = QComboBox(self)
        self.combo.setMinimumWidth(170)
        self.note = QLabel("", self)
        self.note.setObjectName("FaintText")
        layout.addWidget(icon_label)
        layout.addWidget(self.label)
        layout.addWidget(self.combo)
        layout.addWidget(self.note)
        layout.addStretch(1)
        self.combo.currentTextChanged.connect(self._on_change)

    def _on_change(self, text: str) -> None:
        if text:
            self.changed.emit(text)

    def set_samples(self, items: Sequence[str], current: str | None = None, note: str = "") -> None:
        blocked = self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItems(list(items))
        if current and current in items:
            self.combo.setCurrentText(current)
        self.combo.blockSignals(blocked)
        self.note.setText(note)
        self.setVisible(bool(items))

    def current(self) -> str:
        return self.combo.currentText()

    def set_note(self, text: str) -> None:
        self.note.setText(text)


class MetricBox(QFrame):
    """指标小块：图标 + 标题 + 数值 + 备注。"""

    def __init__(self, title: str, parent: QWidget | None = None, icon: str = "") -> None:
        super().__init__(parent)
        self.setObjectName("SubCard")
        layout = vbox(self, margins=(12, 10, 12, 10), spacing=2)

        title_row = QWidget(self)
        title_layout = hbox(title_row, spacing=6)
        self.icon_label = QLabel(title_row)
        self.icon_label.setFixedSize(14, 14)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setPixmap(pixmap(icon, 14, COLORS.accent) if icon else QPixmap())
        self.icon_label.setVisible(bool(icon))
        self.title_block, self.title, self.title_hint = stacked_label(
            title, title_row, "MetricLabel", "MetricHint"
        )
        title_layout.addWidget(self.icon_label)
        title_layout.addWidget(self.title_block)
        title_layout.addStretch(1)

        self.value = QLabel("—")
        self.value.setObjectName("MetricValue")
        self.note = QLabel("")
        self.note.setObjectName("FaintText")
        layout.addWidget(title_row)
        layout.addWidget(self.value)
        layout.addWidget(self.note)

    def set_value(self, value: str, note: str = "") -> None:
        self.value.setText(value)
        self.note.setText(note)
        self.note.setVisible(bool(note))
