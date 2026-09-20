"""Step 2 页面：颜色校正。"""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from ...core import params as P
from ...core import datastore
from ...core.dataio import CalibratedData, RegionData, SampleRow, collect_sample_assets, normalize_hex
from ...core.runner import Command, python_module_command
from ...core.utils import fmt_float, fmt_int, open_with_default_app, reveal_in_file_manager
from .. import checks
from ..icons import pixmap
from ...i18n import tr
from ..components import (
    Banner,
    Card,
    ColorChip,
    CollapsibleCard,
    FieldRow,
    MetricBox,
    SampleSelector,
    collapse_button,
    hbox,
    primary_button,
    secondary_button,
    vbox,
)
from ..param_panel import ParamPanel
from ..theme import COLORS
from .base import BasePage


class Step2Page(BasePage):
    step = 2
    icon_name = "palette"

    def __init__(self, window) -> None:
        super().__init__(window)
        self.calibrated: CalibratedData | None = None
        self.region_data: RegionData | None = None
        self._show_all_regions = False
        self._build_inputs()
        self.add_progress_card()
        self._build_results()
        self._build_footer()
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    def _build_inputs(self) -> None:
        settings = self.window_ref.settings
        card = CollapsibleCard(
            "输入与输出", "校正第一步得到的初始颜色，输出最终 CIE L*a*b* 表型", self,
            icon="folder-open",
        )
        self.input_card = card

        self.region_row = FieldRow("第一步结果表", dialog="open_file", file_filter=checks.TABLE_FILTER,
                                   placeholder="region_data.csv", tooltip="第一步生成的区域颜色与面积表",
                                   icon="table")
        self.region_row.changed.connect(lambda _v: self.refresh_from_disk())
        self.region_row.set_value(settings.step2_region_data)

        # 实测 Lab 与色卡是随软件安装的内置数据，默认直接用安装后的路径
        fixed = datastore.builtin_paths()
        self.real_row = FieldRow("足底实测 Lab", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                 placeholder="real_sorted.txt", allow_reset=True,
                                 tooltip="足底真实 L*a*b*，用于建立拍摄颜色与真实颜色的关系",
                                 icon="pipette")
        self.real_row.set_value(settings.step2_real or str(fixed["step2_real"]))
        self.real_row.set_default(str(fixed["step2_real"]))

        self.card_row = FieldRow("色卡数据", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                 placeholder="color_card.txt", allow_reset=True,
                                 tooltip="色卡在照片中的颜色与标准 Lab 对照",
                                 icon="swatch-book")
        self.card_row.set_value(settings.step2_color_card or str(fixed["step2_color_card"]))
        self.card_row.set_default(str(fixed["step2_color_card"]))

        self.out_row = FieldRow("校正结果文件", dialog="save", file_filter="TSV (*.tsv);;所有文件 (*)",
                                placeholder="pred_calibrated.tsv", allow_reset=True,
                                tooltip="最终 L*a*b* 表型文件；同目录会生成三个诊断文件",
                                icon="file-text")
        self.out_row.set_value(settings.step2_out)
        self.out_row.set_default(settings.step2_out)

        for row in (self.region_row, self.real_row, self.card_row, self.out_row):
            card.add_widget(row)

        mode_row = QWidget(card)
        mode_layout = hbox(mode_row, spacing=12)
        mode_icon = QLabel(mode_row)
        mode_icon.setFixedSize(16, 16)
        mode_icon.setAlignment(Qt.AlignCenter)
        mode_icon.setPixmap(pixmap("sliders-horizontal", 16, COLORS.text_faint))
        mode_label = QLabel(tr("校正模式"))
        mode_label.setObjectName("FieldLabel")
        mode_label.setFixedWidth(168)
        self.mode_combo = QComboBox(mode_row)
        self.mode_combo.addItems([
            tr("自定义校正（使用所选文件）"),
            tr("默认校正（使用软件内置基准数据）"),
        ])
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        mode_layout.addWidget(mode_icon)
        mode_layout.addWidget(mode_label)
        mode_layout.addWidget(self.mode_combo)
        mode_layout.addStretch(1)
        card.add_widget(mode_row)

        actions = QWidget(card)
        actions_layout = hbox(actions, spacing=10)
        self.run_button = primary_button("开始颜色校正", "play")
        self.run_button.clicked.connect(self.start_run)
        self.builtin_button = secondary_button("内置数据", "wand-sparkles")
        self.builtin_button.setToolTip(
            tr("把足底实测 Lab、色卡与参考区域表恢复成软件自带的内置数据（不改动输出路径）")
        )
        self.builtin_button.clicked.connect(self.fill_builtin)
        self.open_output_button = secondary_button("打开结果目录", "folder-open")
        self.open_output_button.clicked.connect(self._open_output_dir)
        actions_layout.addWidget(self.run_button)
        actions_layout.addWidget(self.builtin_button)
        actions_layout.addWidget(self.open_output_button)
        actions_layout.addStretch(1)
        card.add_widget(actions)

        self.summary_line = QLabel("尚未运行颜色校正")
        self.summary_line.setObjectName("HintText")
        card.add_widget(self.summary_line)
        self.banner = Banner("", "info", card)
        self.banner.setVisible(False)
        card.add_widget(self.banner)

        self.add_card(card)

        self.param_panel = ParamPanel(
            [p for p in P.STEP2_PARAMS if p.advanced], self, title="高级参数（列名与唇边校正强度）"
        )
        self.add_card(self.param_panel)
        # 初始模式：默认用软件内置的基准区域表；已经保存过自己的区域表时用自定义校正
        reference = datastore.builtin_path("step2_region_reference")
        saved = self.region_row.value()
        if saved and reference and Path(saved) != Path(reference) and Path(saved).exists():
            self.mode_combo.setCurrentIndex(0)
        else:
            self.mode_combo.setCurrentIndex(1)
            self._on_mode_changed(1)
        self._validate_rows()

    def _on_mode_changed(self, index: int) -> None:
        use_defaults = index == 1
        if use_defaults:
            # 「默认校正」= 软件自带的基准区域表 + 实测 Lab + 标准色卡，全部随软件安装
            fixed = datastore.builtin_paths()
            reference = fixed.get("step2_region_reference")
            if reference:
                self.region_row.set_value(str(reference))
            self.real_row.set_value(str(fixed["step2_real"]))
            self.card_row.set_value(str(fixed["step2_color_card"]))
        for row in (self.region_row, self.real_row, self.card_row):
            row.choose_button.setEnabled(not use_defaults)
        self._validate_rows()

    def use_generated_region_table(self, path: str) -> None:
        """Step 1 跑完后，把新生成的 region_data.csv 自动填进本页（切到自定义校正）。"""
        if not path:
            return
        self.mode_combo.setCurrentIndex(0)  # 自定义校正
        self.region_row.set_value(str(path))
        self._validate_rows()
        self.summary_line.setText(
            tr("已自动填入第一步生成的区域表：{name}").format(name=Path(path).name)
        )

    def fill_builtin(self) -> None:
        """把这一页的输入恢复成软件自带的内置数据（输出路径不动）。"""
        report = datastore.ensure_data()
        self.log_data_install(report)
        fixed = datastore.builtin_paths()
        self.mode_combo.setCurrentIndex(1)  # 默认校正
        self.region_row.set_value(str(fixed["step2_region_reference"]))
        self.real_row.set_value(str(fixed["step2_real"]))
        self.card_row.set_value(str(fixed["step2_color_card"]))
        if self.window_ref.settings.project_name:
            self.out_row.set_value(str(self.window_ref.settings.step2_out))
        self._validate_rows()
        self.refresh_from_disk()
        self.summary_line.setText(tr("已使用软件自带的内置数据（参考区域表 + 实测 Lab + 色卡）"))

    def _validate_rows(self) -> None:
        self.region_row.validate(checks.check_asset)
        self.real_row.validate(checks.check_asset)
        self.card_row.validate(checks.check_asset)
        self.out_row.validate(checks.check_output_file)
        problems: list[str] = []
        for row, label in (
            (self.region_row, "第一步结果表"),
            (self.real_row, "足底实测 Lab"),
            (self.card_row, "色卡数据"),
        ):
            if row.value() and not Path(row.value()).exists():
                problems.append(label)
        if problems:
            self.banner.set_state("warn", "文件不存在：" + "、".join(problems))
        else:
            self.banner.setVisible(False)

    # ------------------------------------------------------------------
    def _build_results(self) -> None:
        card = Card("校正结果", "每个区域的最终 CIE L*a*b* 颜色表型（保留两位小数）", self,
                    icon="swatch-book")

        top = QWidget(card)
        top_layout = hbox(top, spacing=14)
        self.selector = SampleSelector("当前样本", top)
        self.selector.changed.connect(self._update_sample)
        self.anchor_label = QLabel("")
        self.anchor_label.setObjectName("FaintText")
        top_layout.addWidget(self.selector)
        top_layout.addWidget(self.anchor_label)
        top_layout.addStretch(1)
        self.all_regions_toggle = collapse_button("显示全部区域（含全部斑纹 / 浅色斑纹）", False)
        self.all_regions_toggle.clicked.connect(self._toggle_all_regions)
        top_layout.addWidget(self.all_regions_toggle)
        card.add_widget(top)

        metrics = QWidget(card)
        metrics_layout = QGridLayout(metrics)
        metrics_layout.setContentsMargins(0, 0, 0, 0)
        metrics_layout.setHorizontalSpacing(12)
        self.metric_boxes = {
            "samples": MetricBox("校正样本数", metrics, icon="footprints"),
            "anchored": MetricBox("实测锚定", metrics, icon="pipette"),
            "card_pairs": MetricBox("色卡色块", metrics, icon="swatch-book"),
        }
        for index, box in enumerate(self.metric_boxes.values()):
            metrics_layout.addWidget(box, 0, index)
            metrics_layout.setColumnStretch(index, 1)
        card.add_widget(metrics)

        self.table = QTableWidget(0, 4, card)
        self.table.setHorizontalHeaderLabels([
            tr("组织区域"), tr("分割结果"), tr("校正前代表颜色"), tr("最终 CIE L*a*b*")
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Fixed)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(1, 180)
        self.table.setColumnWidth(2, 190)
        self.table.setColumnWidth(3, 300)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        card.add_widget(self.table)

        self.detail_line = QLabel("")
        self.detail_line.setObjectName("FaintText")
        self.detail_line.setWordWrap(True)
        card.add_widget(self.detail_line)

        self.add_card(card)

    def _build_footer(self) -> None:
        self.prev_button = secondary_button("上一步：图像分割", "arrow-left")
        self.prev_button.clicked.connect(lambda: self.window_ref.go_to_step(1))
        self.diag_button = secondary_button("查看诊断文件", "file-text")
        self.diag_button.setToolTip(tr("查看诊断文件"))
        self.diag_button.clicked.connect(self._show_diagnostics)
        self.export_button = secondary_button("导出 pred_calibrated.tsv", "download")
        self.export_button.setToolTip(tr("导出 pred_calibrated.tsv"))
        self.export_button.clicked.connect(self._export)
        self.next_button = primary_button("下一步：表型预测", "arrow-right")
        self.next_button.clicked.connect(lambda: self.window_ref.go_to_step(3))
        self.add_footer_button(self.prev_button)
        self.add_footer_button(self.diag_button)
        self.add_footer_button(self.export_button)
        self.add_footer_button(self.next_button)

    # ------------------------------------------------------------------
    def collect_values(self) -> dict:
        values = {
            "all": self.region_row.value(),
            "real": self.real_row.value(),
            "color_card": self.card_row.value(),
            "out": self.out_row.value(),
        }
        values.update(self.param_panel.values())
        return values

    def start_run(self) -> None:
        values = self.collect_values()
        for key, label in (("all", "第一步结果表"), ("real", "足底实测 Lab"), ("color_card", "色卡数据")):
            if not values.get(key) or not Path(values[key]).exists():
                self.show_message(
                    "缺少必要输入",
                    tr("请确认{label}存在：{value}").format(
                        label=tr(label), value=values.get(key) or tr("尚未选择")
                    ),
                    "error",
                )
                return
        if not values.get("out"):
            self.show_message("缺少输出路径", "请先选择校色结果文件的保存位置。", "warn")
            return
        target = Path(values["out"]).expanduser()
        if target.is_dir():
            # 早期版本会在文件名位置建出一个同名目录，这里顺手清掉空目录
            try:
                if not any(target.iterdir()):
                    target.rmdir()
            except OSError:
                pass
        if target.is_dir():
            self.show_message(
                "输出路径不可用",
                tr("校正结果文件的位置上存在同名目录：{path}\n请换一个文件名或先删除该目录。").format(
                    path=target
                ),
                "error",
            )
            return
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.show_message("输出路径不可用",
                              tr("无法创建输出目录：{error}").format(error=exc), "error")
            return

        settings = self.window_ref.settings
        settings.step2_region_data = values["all"]
        settings.step2_real = values["real"]
        settings.step2_color_card = values["color_card"]
        settings.step2_out = values["out"]

        argv = P.build_argv(P.STEP2_PARAMS, values)
        command = Command(python_module_command("genophe3d.pipeline.color_calibration", argv),
                          label="Step 2 颜色校正")
        self.summary_line.setText(tr("正在进行颜色校正…"))
        self.run_commands([command], busy_label="正在拟合颜色校正模型…")

    def on_finished(self, ok: bool, message: str) -> None:
        super().on_finished(ok, message)
        if not ok:
            self.summary_line.setText(tr("颜色校正失败：{message}").format(message=message))
            return
        samples = self._last_result.get("samples")
        anchored = self._last_result.get("anchored_samples")
        if samples is not None:
            text = tr("校正完成：{samples} 个样本").format(samples=samples)
            if anchored is not None:
                text += tr("（{count} 个有足底实测锚定）").format(count=anchored)
            text += tr(" · 已生成 pred_calibrated.tsv")
            self.summary_line.setText(text)
        self.window_ref.mark_step_complete(2)
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    def refresh_from_disk(self) -> None:
        self._load_region_data()
        path = self.out_row.value()
        if not path:
            path = str(Path(self.region_row.value() or "").parent / "pred_calibrated.tsv")
        target = Path(path)
        if not target.exists():
            self.summary_line.setText(tr("尚未找到 pred_calibrated.tsv，请先运行颜色校正。"))
            return
        try:
            self.calibrated = CalibratedData(target)
        except Exception as exc:  # noqa: BLE001 - 展示可读错误
            self.summary_line.setText(tr("读取校正结果失败：{exc}").format(exc=exc))
            return
        samples = self.calibrated.sample_ids()
        current = self.selector.current()
        self.selector.set_samples(samples, current=current or None,
                                  note=tr("共 {count} 个样本 · {name}").format(
                                      count=len(samples), name=target.name))
        self.summary_line.setText(
            tr("已载入 {count} 个样本的校正结果 · {path}").format(
                count=len(samples), path=target
            )
        )
        self.set_header_status("ok", tr("结果已载入"))
        self.input_card.set_summary(tr("{count} 个样本 · {name}").format(
            count=len(samples), name=target.name))
        # 「输入与输出」保持默认展开，用户想腾出高度可以自己点「收起输入」。
        self._update_metrics()
        if samples:
            self._update_sample(self.selector.current())

    def _load_region_data(self) -> None:
        path = self.region_row.value()
        if path and Path(path).exists():
            try:
                self.region_data = RegionData(path)
            except Exception:  # noqa: BLE001
                self.region_data = None

    def _update_metrics(self) -> None:
        if not self.calibrated:
            return
        frame = self.calibrated.frame
        self.metric_boxes["samples"].set_value(f"{frame.shape[0]}", tr("个样本"))
        if {"Pedal_sole_L", "Pedal_sole_a", "Pedal_sole_b"}.issubset(frame.columns):
            anchored = int(frame[["Pedal_sole_L", "Pedal_sole_a", "Pedal_sole_b"]].notna().all(axis=1).sum())
            self.metric_boxes["anchored"].set_value(
                f"{anchored}/{frame.shape[0]}",
                tr("无实测锚定的样本使用平均偏移量"),
            )
        for card in (self.card_row.value(),):
            if card and Path(card).exists():
                try:
                    rows = sum(1 for _ in open(card, encoding="utf-8", errors="ignore")) - 1
                    self.metric_boxes["card_pairs"].set_value(f"{max(0, rows)}", tr("色卡对照数量"))
                except OSError:
                    pass

    def _toggle_all_regions(self) -> None:
        self._show_all_regions = self.all_regions_toggle.isChecked()
        from ..icons import icon
        from ..theme import COLORS

        self.all_regions_toggle.setIcon(
            icon("chevron-down" if self._show_all_regions else "chevron-right", COLORS.text_muted, 15)
        )
        self._update_sample(self.selector.current())

    # ------------------------------------------------------------------
    def _update_sample(self, sample_id: str) -> None:
        if not self.calibrated or not sample_id:
            return
        row = self.calibrated.row_for(sample_id)
        if row is None:
            return
        regions = list(self.calibrated.regions)
        if self._show_all_regions:
            for region in P.EXTRA_REGIONS:
                if self.calibrated.has_region(region):
                    regions.append(region)
        self.table.setRowCount(0)
        for region in regions:
            self.table.insertRow(self.table.rowCount())
            row_index = self.table.rowCount() - 1
            self.table.setRowHeight(row_index, 104)
            self.table.setItem(row_index, 0, self._region_item(region, row))
            self.table.setCellWidget(row_index, 1, self._thumb_widget(region, sample_id))
            self.table.setCellWidget(row_index, 2, self._chip_widget(region, row))
            self.table.setCellWidget(row_index, 3, self._lab_widget(region, row))
        self.table.setFixedHeight(44 + 104 * max(1, self.table.rowCount()))

        anchored = self.calibrated.has_measured_anchor(row)
        self.anchor_label.setText(
            tr("足底有实测 Lab 锚定") if anchored
            else tr("无个体实测锚定（使用训练样本平均偏移量）")
        )
        self.detail_line.setText(
            tr("说明：最终颜色使用 *_final_model 字段；校正前颜色为第一步提取的拍摄颜色，")
            + tr("两者对比可直观看出光照与相机偏差被修正的程度。")
        )

    def _region_item(self, region: P.Region, row) -> QTableWidgetItem:
        area = row.get(region.area_col, None)
        pct = row.get(region.pct_col, None) if region.pct_col else None
        lines = [region.label]
        detail_bits = []
        try:
            if area is not None and str(area) != "nan":
                detail_bits.append(f"{fmt_int(float(area))} px")
        except (TypeError, ValueError):
            pass
        try:
            if pct is not None and str(pct) != "nan":
                detail_bits.append(tr("占上足 {pct:.2f}%").format(pct=float(pct)))
        except (TypeError, ValueError):
            pass
        if detail_bits:
            lines.append(" · ".join(detail_bits))
        item = QTableWidgetItem("\n".join(lines))
        item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        return item

    def _thumb_widget(self, region: P.Region, sample_id: str) -> QWidget:
        container = QWidget(self.table)
        layout = hbox(container, margins=(8, 6, 8, 6), spacing=8)
        label = QLabel(container)
        label.setFixedSize(140, 78)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet(f"background: #FFFFFF; border: 1px solid {COLORS.border}; border-radius: 6px;")
        path = self._region_image(region, sample_id)
        if path and Path(path).exists():
            from PySide6.QtGui import QPixmap

            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                label.setPixmap(pixmap.scaled(136, 74, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            label.setText("—")
        layout.addWidget(label)
        return container

    def _chip_widget(self, region: P.Region, row) -> QWidget:
        container = QWidget(self.table)
        layout = vbox(container, margins=(8, 6, 8, 6), spacing=4)
        hex_value = normalize_hex(str(row.get(region.color_col, "")) if region.color_col in row.index else "")
        chip = ColorChip(hex_value, container, height=42)
        chip.setFixedWidth(140)
        text = QLabel(hex_value or "—", container)
        text.setObjectName("HexCaption")
        text.setAlignment(Qt.AlignLeft)
        layout.addWidget(chip)
        layout.addWidget(text)
        return container

    def _lab_widget(self, region: P.Region, row) -> QWidget:
        container = QWidget(self.table)
        layout = hbox(container, margins=(8, 6, 8, 6), spacing=16)
        L, a, b = self.calibrated.lab(region, row) if self.calibrated else (None, None, None)
        for name, value in (("L*", L), ("a*", a), ("b*", b)):
            block = QWidget(container)
            block_layout = vbox(block, spacing=0)
            caption = QLabel(name, block)
            caption.setObjectName("MetricLabel")
            number = QLabel(fmt_float(value, 2), block)
            number.setStyleSheet("font-size: 17px; font-weight: 700; color: #0B4753;")
            block_layout.addWidget(caption)
            block_layout.addWidget(number)
            layout.addWidget(block)
        layout.addStretch(1)
        return container

    def _region_image(self, region: P.Region, sample_id: str) -> Path | None:
        if not self.region_data:
            return None
        sample: SampleRow | None = self.region_data.find(sample_id)
        if sample is None:
            return None
        step1_output = Path(self.region_row.value()).parent
        assets = collect_sample_assets(step1_output, sample, None)
        return assets.region_image(region.key)

    # ------------------------------------------------------------------
    def _open_output_dir(self) -> None:
        path = self.out_row.value()
        reveal_in_file_manager(path or self.region_row.value())

    def _show_diagnostics(self) -> None:
        if not self.calibrated:
            self.show_message("尚未生成", "请先运行颜色校正。", "warn")
            return
        paths = self.calibrated.diagnostic_paths
        if not paths:
            self.show_message("没有诊断文件", "当前结果目录中没有找到诊断文件。", "warn")
            return
        from ..components import DataTable
        from ...core.dataio import read_table

        lines = []
        for path in paths:
            try:
                frame = read_table(path)
                lines.append(tr("{name}：{rows} 行 × {cols} 列").format(
                    name=path.name, rows=frame.shape[0], cols=frame.shape[1]))
            except Exception as exc:  # noqa: BLE001
                lines.append(tr("{name}：读取失败（{exc}）").format(name=path.name, exc=exc))
        detail = "\n".join(lines)
        open_with_default_app(paths[0])
        self.show_message("诊断文件",
                          detail + "\n\n" + tr("已在系统中打开：{name}").format(name=paths[0].name))

    def _export(self) -> None:
        path = Path(self.out_row.value()) if self.out_row.value() else None
        if not path or not path.exists():
            self.show_message("尚未生成", "请先运行颜色校正。", "warn")
            return
        from PySide6.QtWidgets import QFileDialog

        target, _ = QFileDialog.getSaveFileName(self, tr("导出 pred_calibrated.tsv"),
                                                str(Path.home() / path.name), "TSV (*.tsv)")
        if target:
            shutil.copyfile(path, target)
            self.show_message("导出完成", tr("已导出到：{target}").format(target=target))

    def activate(self) -> None:
        self._validate_rows()
        if not self.selector.current():
            self.refresh_from_disk()
