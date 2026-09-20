"""根据参数声明自动生成"高级参数"面板。

界面中的高级参数与命令行参数一一对应，避免出现"界面少一个参数"的情况。
"""

from __future__ import annotations

from typing import Any, Sequence

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..core.params import Param
from ..i18n import en, is_english, tr
from .components import Card, ElidedLabel, ghost_button, stacked_label
from .theme import COLORS

#: 参数名一列的宽度：中文一行 + 英文一行都能放下，各列对齐
LABEL_WIDTH = 132
#: 分组线框的内边距与标题高度
LEGEND_HEIGHT = 18


class FieldSet(QFrame):
    """带标题的线框分组：标题压在左上角边框上（类似 HTML fieldset / legend）。

    标题用卡片底色遮住一段边框线，所以看起来是「线框 + 标题嵌在线上」，
    而不是把标题随意浮在左上角。
    """

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FieldSet")
        self.setAttribute(Qt.WA_StyledBackground, False)
        self._title = title
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(16, LEGEND_HEIGHT + 8, 16, 14)
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(12)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 接口
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        body = QRectF(self.rect()).adjusted(0.5, LEGEND_HEIGHT / 2 + 0.5, -0.5, -0.5)
        painter.setPen(QPen(QColor(COLORS.border), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(body, 10, 10)
        if not self._title:
            painter.end()
            return
        metrics = self.fontMetrics()
        width = min(metrics.horizontalAdvance(self._title) + 14, max(0, self.width() - 24))
        legend = QRectF(14, 0, width, LEGEND_HEIGHT)
        painter.fillRect(legend, QColor(COLORS.card))
        painter.setPen(QColor(COLORS.text_muted))
        painter.drawText(legend.adjusted(6, 0, 0, 0),
                         int(Qt.AlignVCenter | Qt.AlignLeft), self._title)
        painter.end()


class ParamPanel(Card):
    """可折叠的高级参数面板（默认展开，用户可自行收起）。"""

    #: 每列（标签 + 控件）大致需要的宽度；窗口更窄时自动减少列数，避免被裁切
    COLUMN_MIN_WIDTH = 330
    #: 参数控件的最小宽度（不跟随窗口无限变窄）
    FIELD_MIN_WIDTH = 104

    def __init__(
        self,
        params: Sequence[Param],
        parent: QWidget | None = None,
        title: str = "高级参数",
        subtitle: str = "默认值已按项目验证结果设置，通常无需修改",
        columns: int = 3,
        expanded: bool = True,
    ) -> None:
        super().__init__("", parent=parent, padding=(16, 14, 16, 16), spacing=10)
        self._params = list(params)
        self._widgets: dict[str, QWidget] = {}
        self._columns = max(1, columns)
        self._max_columns = max(1, columns)
        self._label_width = 148 if is_english() else LABEL_WIDTH
        self._relayout_pending = False

        toggle = ghost_button(
            tr("收起高级参数") if expanded else tr("{title}（点击展开）").format(title=tr(title)),
            "chevron-down",
        )
        toggle.clicked.connect(lambda: self._toggle(toggle, title))
        reset = ghost_button("全部恢复默认", "refresh")
        reset.clicked.connect(self.reset_defaults)

        row = QWidget(self)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)
        row_layout.addWidget(toggle)
        # 提示文字用可省略的标签：英文提示很长，固定最小宽度会把整页撑宽
        hint = ElidedLabel(tr(subtitle), row)
        hint.setObjectName("FaintText")
        hint.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        row_layout.addWidget(hint, 1)
        row_layout.addWidget(reset)
        self.body_layout.addWidget(row)

        self.container = QWidget(self)
        self.container_layout = QVBoxLayout(self.container)
        self.container_layout.setContentsMargins(0, 4, 0, 0)
        self.container_layout.setSpacing(18)
        self.body_layout.addWidget(self.container)

        self._fieldsets: list[FieldSet] = []
        self._fill_grid()
        self.container.setVisible(expanded)
        self._toggle_button = toggle

    # ------------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt 接口
        super().resizeEvent(event)
        self._apply_columns()

    def _apply_columns(self) -> None:
        """按当前宽度决定用几列参数；变化时延后重建网格。"""
        width = self.container.width() or self.width()
        columns = max(1, min(self._max_columns, width // self.COLUMN_MIN_WIDTH))
        # 迟滞：只有明显超过/低于当前档位才切换，避免拖动窗口时来回重建
        current_need = self._columns * self.COLUMN_MIN_WIDTH
        if columns != self._columns:
            if columns < self._columns and width > current_need - 80:
                return
            if columns > self._columns and width < (self._columns + 1) * self.COLUMN_MIN_WIDTH + 40:
                return
        if columns == self._columns:
            return
        self._columns = columns
        if not self._relayout_pending:
            self._relayout_pending = True
            QTimer.singleShot(0, self._rebuild_grid)

    def _rebuild_grid(self) -> None:
        self._relayout_pending = False
        while self.container_layout.count():
            item = self.container_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._fieldsets = []
        self._fill_grid()

    def _toggle(self, button, title: str) -> None:
        visible = not self.container.isVisible()
        self.container.setVisible(visible)
        button.setText(
            tr("收起高级参数") if visible
            else tr("{title}（点击展开）").format(title=tr(title))
        )

    def _fill_grid(self) -> None:
        groups: dict[str, list[Param]] = {}
        for param in self._params:
            groups.setdefault(param.group or "高级参数", []).append(param)

        for group_name, group_params in groups.items():
            # 每个分组一个线框，标题压在左上角边框上
            fieldset = FieldSet(self._legend_text(group_name), self.container)
            self._fieldsets.append(fieldset)
            row_index = 0
            column = 0
            for param in group_params:
                # 参数名两行显示（中文 + 英文），并把标签列固定宽度，保证各列对齐
                label_block, label, label_hint = stacked_label(
                    param.label, fieldset, "FieldLabel", "FieldHint",
                    Qt.AlignRight | Qt.AlignVCenter,
                )
                label_block.setFixedWidth(self._label_width)
                label.setToolTip(tr(param.help))
                label_hint.setToolTip(tr(param.help))
                widget = self._build_widget(param)
                fieldset.grid.addWidget(label_block, row_index, column * 2)
                fieldset.grid.addWidget(widget, row_index, column * 2 + 1)
                fieldset.grid.setRowMinimumHeight(row_index, 42)
                column += 1
                if column >= self._columns:
                    column = 0
                    row_index += 1
            for index in range(self._columns):
                fieldset.grid.setColumnMinimumWidth(index * 2, self._label_width)
                fieldset.grid.setColumnStretch(index * 2 + 1, 1)
            self.container_layout.addWidget(fieldset)

    @staticmethod
    def _legend_text(group_name: str) -> str:
        """线框标题：中文一行，后面跟同一行的英文小字。"""
        name = tr(group_name)
        if is_english():
            return name
        english = en(group_name)
        return f"{name} · {english}" if english else name

    def _build_widget(self, param: Param) -> QWidget:
        widget: QWidget
        if param.kind == "bool":
            box = QCheckBox()
            box.setChecked(bool(param.default))
            box.setToolTip(tr(param.help))
            widget = box
        elif param.kind == "choice":
            combo = QComboBox()
            combo.addItems(list(param.choices))
            if param.default in param.choices:
                combo.setCurrentText(str(param.default))
            combo.setToolTip(tr(param.help))
            widget = combo
        elif param.kind == "int":
            spin = QSpinBox()
            spin.setRange(int(param.minimum if param.minimum is not None else 0),
                          int(param.maximum if param.maximum is not None else 1_000_000))
            spin.setSingleStep(int(param.step) if param.step else 1)
            spin.setValue(int(param.default or 0))
            spin.setToolTip(tr(param.help))
            if param.suffix:
                spin.setSuffix(f" {param.suffix}")
            widget = spin
        elif param.kind == "float":
            spin_f = QDoubleSpinBox()
            spin_f.setDecimals(max(0, param.decimals))
            spin_f.setRange(float(param.minimum if param.minimum is not None else -1e6),
                            float(param.maximum if param.maximum is not None else 1e6))
            spin_f.setSingleStep(float(param.step or 0.1))
            spin_f.setValue(float(param.default or 0.0))
            spin_f.setToolTip(tr(param.help))
            widget = spin_f
        elif param.kind == "multi":
            line = QLineEdit(", ".join(str(v) for v in (param.default or [])))
            line.setToolTip(tr(param.help))
            widget = line
        else:
            line = QLineEdit("" if param.default is None else str(param.default))
            line.setToolTip(tr(param.help))
            if param.optional:
                line.setPlaceholderText(tr("留空表示使用默认行为"))
            widget = line
        self._widgets[param.key] = widget
        # 统一给一个较小的最小宽度：窗口变窄时控件能被压窄，而不是把整页撑宽
        widget.setMinimumWidth(self.FIELD_MIN_WIDTH)
        return widget

    # ------------------------------------------------------------------
    def values(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for param in self._params:
            widget = self._widgets.get(param.key)
            if widget is None:
                continue
            if isinstance(widget, QCheckBox):
                out[param.key] = widget.isChecked()
            elif isinstance(widget, QComboBox):
                out[param.key] = widget.currentText()
            elif isinstance(widget, QSpinBox):
                out[param.key] = widget.value()
            elif isinstance(widget, QDoubleSpinBox):
                out[param.key] = widget.value()
            elif isinstance(widget, QLineEdit):
                text = widget.text().strip()
                out[param.key] = text
            else:  # pragma: no cover - 目前不存在其它类型
                out[param.key] = None
        return out

    def set_values(self, values: dict[str, Any]) -> None:
        for param in self._params:
            if param.key not in values:
                continue
            value = values[param.key]
            widget = self._widgets.get(param.key)
            if widget is None:
                continue
            if isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, QComboBox):
                index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
            elif isinstance(widget, QSpinBox):
                try:
                    widget.setValue(int(float(value)))
                except (TypeError, ValueError):
                    continue
            elif isinstance(widget, QDoubleSpinBox):
                try:
                    widget.setValue(float(value))
                except (TypeError, ValueError):
                    continue
            elif isinstance(widget, QLineEdit):
                if isinstance(value, (list, tuple)):
                    widget.setText(", ".join(str(v) for v in value))
                else:
                    widget.setText("" if value is None else str(value))

    def reset_defaults(self) -> None:
        self.set_values({param.key: param.default for param in self._params})
