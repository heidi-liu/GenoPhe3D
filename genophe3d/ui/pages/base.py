"""页面基类：统一的标题、滚动内容区、页脚按钮、进度卡片与结果回调。"""

from __future__ import annotations

from typing import Any, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...branding import STEP_PAGE_TITLES
from ...core.runner import Command
from ...i18n import current_language, tr
from ..components import AnimatedIconLabel, Card, ProgressCard, StatusPill
from ..icons import pixmap
from ..theme import COLORS


class BasePage(QWidget):
    """所有步骤页面的公共骨架。"""

    step: int = 1
    icon_name: str = "images"

    def __init__(self, window, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.window_ref = window
        self.setObjectName("Page")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.results: dict[str, Any] = {}
        self._last_result: dict[str, Any] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- 可滚动内容区（位于悬浮页眉下方，滚动时可从半透明页眉后透出） ----
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.content = QWidget()
        self.content.setObjectName("PageContent")
        self.content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.content_layout = QVBoxLayout(self.content)
        self._header_top_pad = 78
        self.content_layout.setContentsMargins(22, self._header_top_pad, 22, 12)
        self.content_layout.setSpacing(16)
        self.scroll.setWidget(self.content)
        root.addWidget(self.scroll, 1)

        # ---- 页脚按钮区 ----
        self.footer = QWidget(self)
        self.footer_layout = QHBoxLayout(self.footer)
        self.footer_layout.setContentsMargins(22, 10, 22, 14)
        self.footer_layout.setSpacing(10)
        self.footer_layout.addStretch(1)
        root.addWidget(self.footer)

        # ---- 悬浮半透明页眉 ----
        self.header = QWidget(self)
        self.header.setObjectName("PageHeader")
        self.header.setAttribute(Qt.WA_StyledBackground, True)
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(22, 16, 22, 12)
        header_layout.setSpacing(14)

        badge = AnimatedIconLabel(
            self.icon_name, 24, COLORS.primary, self.header, canvas_size=42, rotate_deg=8.0
        )
        badge.setObjectName("PageBadge")

        text_block = QWidget(self.header)
        text_layout = QVBoxLayout(text_block)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)
        title_cn, title_en = STEP_PAGE_TITLES.get(self.step, ("", ""))
        self.title_label = QLabel(title_en if current_language() == "en" else title_cn, text_block)
        self.title_label.setObjectName("PageTitle")
        self.title_label.setWordWrap(True)
        self.subtitle_label = QLabel("" if current_language() == "en" else title_en, text_block)
        self.subtitle_label.setObjectName("PageSubtitle")
        self.subtitle_label.setVisible(current_language() != "en")
        text_layout.addWidget(self.title_label)
        text_layout.addWidget(self.subtitle_label)

        self.header_status = StatusPill(tr("等待运行"), "idle", self.header)

        header_layout.addWidget(badge)
        header_layout.addWidget(text_block, 1)
        header_layout.addWidget(self.header_status)
        self.header.raise_()

        # ---- 进度卡片（由子类插入到合适位置） ----
        self.progress_card = ProgressCard(self)
        self.progress_card.setVisible(False)
        self.progress_card.cancel_requested.connect(self.window_ref.cancel_job)
        self._progress_inserted = False

    def _sync_header_geometry(self) -> None:
        if not hasattr(self, "header"):
            return
        width = max(0, self.width())
        header_h = max(self.header.sizeHint().height(), 70)
        self.header.setGeometry(0, 0, width, header_h)
        self.header.raise_()
        top_pad = header_h + 12
        if top_pad != self._header_top_pad:
            self._header_top_pad = top_pad
            self.content_layout.setContentsMargins(22, top_pad, 22, 12)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._sync_header_geometry()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_header_geometry()

    # ------------------------------------------------------------------
    # 布局辅助
    # ------------------------------------------------------------------
    def add_card(self, card: QWidget) -> QWidget:
        self.content_layout.addWidget(card)
        return card

    def add_progress_card(self) -> None:
        if not self._progress_inserted:
            self.content_layout.addWidget(self.progress_card)
            self._progress_inserted = True

    def add_footer_button(self, button: QWidget) -> None:
        self.footer_layout.addWidget(button)

    def add_footer_stretch(self) -> None:
        self.footer_layout.addStretch(1)

    # ------------------------------------------------------------------
    # 运行任务
    # ------------------------------------------------------------------
    def run_commands(self, commands: Sequence[Command], busy_label: str = "正在运行分析…",
                     extra_env: dict[str, str] | None = None) -> bool:
        if not commands:
            return False
        if self.window_ref.job_running():
            QMessageBox.warning(self, tr("已有任务在运行"), tr("请等待当前任务结束或先取消当前任务。"))
            return False
        self.results = {}
        self.progress_card.set_stage(tr(busy_label))
        self.progress_card.set_metric("detail", "")
        self.progress_card.start()
        self.progress_card.setVisible(True)
        self.progress_card.repaint()
        self.set_header_status("running", tr("运行中"))
        self.on_run_started()
        return self.window_ref.run_job(self, list(commands), extra_env)

    def set_header_status(self, state: str, text: str) -> None:
        self.header_status.set_state(state, text)

    def show_message(self, title: str, text: str, level: str = "info") -> None:
        box = QMessageBox(self)
        box.setWindowTitle(tr(title))
        box.setText(tr(text))
        box.setIcon({"info": QMessageBox.Information, "warn": QMessageBox.Warning,
                     "error": QMessageBox.Critical}.get(level, QMessageBox.Information))
        box.exec()

    # ------------------------------------------------------------------
    # 子类可覆盖的回调
    # ------------------------------------------------------------------
    def on_run_started(self) -> None:
        pass

    def on_progress(self, payload: dict) -> None:
        message = payload.get("message") or payload.get("stage") or ""
        current = payload.get("current")
        total = payload.get("total")
        if current is not None and total:
            self.progress_card.set_progress(float(current), float(total), message)
        else:
            self.progress_card.set_stage(message)
            self.progress_card.set_busy(True)

        bits: list[str] = []
        if payload.get("model") and payload.get("models"):
            bits.append(tr("子模型 {model}/{models}").format(model=payload["model"],
                                                            models=payload["models"]))
        if payload.get("samples") is not None and payload.get("samples_total"):
            bits.append(tr("样本 {samples}/{total}").format(samples=payload["samples"],
                                                            total=payload["samples_total"]))
        elif payload.get("epoch") and payload.get("epochs"):
            bits.append(tr("第 {epoch}/{epochs} 轮").format(epoch=payload["epoch"],
                                                            epochs=payload["epochs"]))
        stage_names = {"train": tr("训练"), "predict": tr("预测"), "shap": tr("SHAP 计算"),
                       "plot": tr("绘图"), "load": tr("读取数据")}
        if payload.get("phase") in stage_names:
            bits.insert(0, tr("阶段：{stage}").format(stage=stage_names[payload["phase"]]))
        self.progress_card.set_metric("detail", " · ".join(bits))

    def on_result(self, payload: dict) -> None:
        self._last_result = payload
        self.results.update(payload)

    def on_finished(self, ok: bool, message: str) -> None:
        self.progress_card.stop()
        if ok:
            self.progress_card.set_progress(1, 1, tr("已完成"))
            self.progress_card.setVisible(False)
            self.set_header_status("ok", tr("已完成"))
        else:
            self.progress_card.setVisible(True)
            self.set_header_status("error", tr("失败"))
            self.progress_card.set_stage(message or tr("任务失败"))

    def refresh_from_disk(self) -> None:
        """从磁盘重新读取已有结果（页面切换或结果写入后调用）。"""
        pass

    def log_data_install(self, report) -> None:
        """内置数据刚安装（或恢复）时写一条运行日志。"""
        if report is None or report.skipped:
            return
        from ...core import datastore

        if report.errors:
            self.window_ref.append_log(
                tr("内置数据安装不完整：{detail}").format(detail=report.summary())
            )
            return
        self.window_ref.append_log(
            tr("内置数据已就绪：{path}（{count} 个文件）").format(
                path=datastore.data_root(), count=len(report.created)
            )
        )

    def activate(self) -> None:
        """页面被切换到前台时调用。"""
        pass

    # ------------------------------------------------------------------
    def make_card(self, title: str, subtitle: str = "") -> Card:
        return Card(title, subtitle, self)

    def label(self, text: str, object_name: str = "") -> QLabel:
        widget = QLabel(tr(text))
        if object_name:
            widget.setObjectName(object_name)
        return widget
