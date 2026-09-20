"""Step 1 页面：图像分割"""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QWidget,
)

from ...core import params as P
from ...core import datastore
from ...core.dataio import RegionData, collect_sample_assets, normalize_hex
from ...core.runner import Command, python_module_command
from ...core.utils import fmt_int, open_with_default_app, reveal_in_file_manager
from ...i18n import tr, tr_join
from ..param_panel import ParamPanel
from .. import checks
from ..components import (
    AreaShareBar,
    Banner,
    Card,
    CollapsibleCard,
    DataTable,
    FieldRow,
    ImageTile,
    MetricBox,
    RegionTile,
    SampleSelector,
    collapse_button,
    ghost_button,
    primary_button,
    secondary_button,
)
from .base import BasePage


class Step1Page(BasePage):
    step = 1
    icon_name = "scan-line"

    def __init__(self, window) -> None:
        super().__init__(window)
        self.region_data: RegionData | None = None
        self._tiles: dict[str, RegionTile] = {}
        self._build_inputs()
        self.add_progress_card()
        self._build_results()
        self._build_footer()
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    # 输入区
    # ------------------------------------------------------------------
    def _build_inputs(self) -> None:
        settings = self.window_ref.settings
        card = CollapsibleCard("输入与输出", "选择图片目录、结果目录与两个 YOLO 分割模型", self,
                               icon="folder-open")
        self.input_card = card

        self.input_row = FieldRow("图像文件夹", dialog="dir", placeholder="选择包含鲍鱼照片的文件夹",
                                  tooltip="程序只读取文件名符合模式且扩展名匹配的图片",
                                  icon="images")
        self.input_row.changed.connect(self._on_input_changed)
        self.input_row.set_value(settings.step1_input_dir)

        self.output_row = FieldRow("输出目录", dialog="dir", placeholder="选择保存分割结果的目录",
                                   allow_reset=True, icon="folder-output")
        self.output_row.changed.connect(lambda _v: self.refresh_from_disk())
        self.output_row.set_value(settings.step1_output_dir)

        self.model3_row = FieldRow("三部位模型", dialog="open_file", file_filter=checks.MODEL_FILTER,
                                   placeholder="threeparts_best.pt", tooltip="识别足底 / 唇边 / 上足",
                                   icon="box", allow_reset=True)
        self.model3_row.set_value(settings.step1_model_3parts)
        self.model3_row.set_default(str(datastore.builtin_path("step1_model_3parts")))

        self.modelp_row = FieldRow("斑纹模型", dialog="open_file", file_filter=checks.MODEL_FILTER,
                                   placeholder="patterns_best.pt", tooltip="识别上足表面斑纹",
                                   icon="wand-sparkles", allow_reset=True)
        self.modelp_row.set_value(settings.step1_model_pattern)
        self.modelp_row.set_default(str(datastore.builtin_path("step1_model_pattern")))

        for row in (self.input_row, self.output_row, self.model3_row, self.modelp_row):
            card.add_widget(row)

        actions = QWidget(card)
        actions_layout = QHBoxLayout(actions)
        actions_layout.setContentsMargins(0, 4, 0, 0)
        actions_layout.setSpacing(10)
        self.run_button = primary_button("开始分割", "play")
        self.run_button.clicked.connect(self.start_run)
        self.demo_button = secondary_button("示例照片", "images")
        self.demo_button.setToolTip(tr("只填入软件自带的示例照片目录（图像文件夹）"))
        self.demo_button.clicked.connect(self.fill_demo)
        self.open_output_button = secondary_button("打开输出目录", "folder-open")
        self.open_output_button.clicked.connect(
            lambda: reveal_in_file_manager(self.output_row.value())
        )
        actions_layout.addWidget(self.run_button)
        actions_layout.addWidget(self.demo_button)
        actions_layout.addWidget(self.open_output_button)
        actions_layout.addStretch(1)
        card.add_widget(actions)

        self.summary_line = QLabel(tr("尚未运行分割"))
        self.summary_line.setObjectName("HintText")
        card.add_widget(self.summary_line)

        self.banner = Banner("", "info", card)
        self.banner.setVisible(False)
        card.add_widget(self.banner)

        self.add_card(card)

        remaining = [p for p in P.STEP1_PARAMS if p.advanced]
        self.param_panel = ParamPanel(remaining, self, title="高级参数（分割与颜色统计）")
        self.add_card(self.param_panel)

        self._validate_rows()

    def fill_demo(self) -> None:
        """填入示例照片目录。

        示例数据只有照片：两个模型权重、输出目录分别来自内置数据与当前项目，
        不受这个按钮影响。
        """
        report = datastore.ensure_data()
        self.log_data_install(report)
        images = datastore.demo_images_dir()
        if not images.is_dir() or not any(images.glob("*.png")):
            self.show_message(
                "示例数据不可用",
                "没有找到示例照片。可在「设置与环境检测 → 内置数据」里执行恢复。",
                "warn",
            )
            return
        self.input_row.set_value(str(images))
        self._validate_rows()
        self.refresh_from_disk()
        self.summary_line.setText(
            tr("已填入示例照片目录：{path}").format(path=images)
        )

    def _validate_rows(self) -> None:
        self.input_row.validate(checks.check_image_dir)
        self.output_row.validate(checks.check_dir)
        self.model3_row.validate(checks.check_asset)
        self.modelp_row.validate(checks.check_asset)
        missing: list[str] = []
        if self.model3_row.value() and not Path(self.model3_row.value()).exists():
            missing.append("三部位模型")
        if self.modelp_row.value() and not Path(self.modelp_row.value()).exists():
            missing.append("斑纹模型")
        if not self.input_row.value():
            missing.append("图像文件夹")
        if missing:
            self.banner.set_state("warn", tr("请先确认：") + tr_join(tr(item) for item in missing))
        else:
            self.banner.setVisible(False)

    def _on_input_changed(self, _value: str) -> None:
        self._validate_rows()

    # ------------------------------------------------------------------
    # 结果区
    # ------------------------------------------------------------------
    def _build_results(self) -> None:
        card = Card("样本分割结果", "按“原始图片 → 区域分割 → 代表颜色”顺序展示", self,
                    icon="images")

        selector_row = QWidget(card)
        selector_layout = QHBoxLayout(selector_row)
        selector_layout.setContentsMargins(0, 0, 0, 0)
        selector_layout.setSpacing(14)
        self.selector = SampleSelector("当前样本", selector_row)
        self.selector.changed.connect(self._on_sample_changed)
        selector_layout.addWidget(self.selector)
        selector_layout.addStretch(1)
        self.csv_button = ghost_button("查看 CSV", "table")
        self.csv_button.clicked.connect(self._open_csv)
        selector_layout.addWidget(self.csv_button)
        card.add_widget(selector_row)

        metrics_row = QWidget(card)
        metrics_layout = QGridLayout(metrics_row)
        metrics_layout.setContentsMargins(0, 0, 0, 0)
        metrics_layout.setHorizontalSpacing(12)
        self.metric_boxes: dict[str, MetricBox] = {}
        for index, (key, title, metric_icon) in enumerate(
            (
                ("pedalsole", "足底面积", "footprints"),
                ("pedal_margins", "唇边面积", "ruler"),
                ("epipodium", "上足面积", "layers"),
                ("patterns_deep", "深色面积", "circle-dot"),
                ("epipodium_nonpattern", "非斑纹面积", "circle-dashed"),
            )
        ):
            box = MetricBox(title, metrics_row, icon=metric_icon)
            metrics_layout.addWidget(box, 0, index)
            metrics_layout.setColumnStretch(index, 1)
            self.metric_boxes[key] = box
        card.add_widget(metrics_row)

        tiles_row = QWidget(card)
        tiles_layout = QGridLayout(tiles_row)
        tiles_layout.setContentsMargins(0, 0, 0, 0)
        tiles_layout.setHorizontalSpacing(12)
        tiles_layout.setVerticalSpacing(12)

        self.original_tile = ImageTile("原始图片", tiles_row, image_height=230, trim=False)
        tiles_layout.addWidget(self.original_tile, 0, 0)
        tiles_layout.setColumnStretch(0, 1)
        for index, region in enumerate(P.PRIMARY_REGIONS, start=1):
            tile = RegionTile(region.label, tiles_row, image_height=230)
            tiles_layout.addWidget(tile, 0, index)
            tiles_layout.setColumnStretch(index, 1)
            self._tiles[region.key] = tile
        card.add_widget(tiles_row)

        self.share_bar = AreaShareBar(card)
        card.add_widget(self.share_bar)

        self.detail_table = DataTable(
            ["区域", "面积（像素）", "占上足比例", "代表颜色"], card
        )
        self.detail_table.set_column_widths([-1, 160, 140, 140])
        card.add_widget(self.detail_table)

        self.extra_toggle = collapse_button("其它中间结果（整体掩膜 / 全部斑纹 / 浅色斑纹）", False)
        self.extra_toggle.clicked.connect(self._toggle_extra)
        card.add_widget(self.extra_toggle)

        self.extra_container = QWidget(card)
        self.extra_layout = QGridLayout(self.extra_container)
        self.extra_layout.setContentsMargins(0, 0, 0, 0)
        self.extra_layout.setHorizontalSpacing(12)
        self.extra_layout.setVerticalSpacing(12)
        self.extra_container.setVisible(False)
        card.add_widget(self.extra_container)

        self.add_card(card)

    def _build_footer(self) -> None:
        self.export_button = secondary_button("导出 region_data.csv", "download")
        self.export_button.setToolTip(tr("导出 region_data.csv"))
        self.export_button.clicked.connect(self._export_csv)
        self.next_button = primary_button("下一步：颜色校正", "arrow-right")
        self.next_button.clicked.connect(lambda: self.window_ref.go_to_step(2))
        self.add_footer_button(self.export_button)
        self.add_footer_button(self.next_button)

    # ------------------------------------------------------------------
    # 运行
    # ------------------------------------------------------------------
    def collect_values(self) -> dict:
        values = {
            "input_dir": self.input_row.value(),
            "output_dir": self.output_row.value(),
            "model_3parts": self.model3_row.value(),
            "model_pattern": self.modelp_row.value(),
        }
        values.update(self.param_panel.values())
        return values

    def start_run(self) -> None:
        values = self.collect_values()
        missing = [key for key in ("input_dir", "output_dir", "model_3parts", "model_pattern")
                   if not values.get(key)]
        if missing:
            self.show_message("缺少必要输入", "请先选择图像文件夹、结果输出目录以及两个分割模型。", "warn")
            return
        for key, label in (("model_3parts", "三部位模型"), ("model_pattern", "斑纹模型")):
            if not Path(values[key]).exists():
                self.show_message("模型文件不存在",
                                  tr("{label}：{value}").format(label=tr(label), value=values[key]),
                                  "error")
                return
        if not Path(values["input_dir"]).is_dir():
            self.show_message("图像文件夹不存在", values["input_dir"], "error")
            return

        self.window_ref.settings.step1_input_dir = values["input_dir"]
        self.window_ref.settings.step1_output_dir = values["output_dir"]
        self.window_ref.settings.step1_model_3parts = values["model_3parts"]
        self.window_ref.settings.step1_model_pattern = values["model_pattern"]

        argv = P.build_argv(P.STEP1_PARAMS, values)
        command = Command(python_module_command("genophe3d.pipeline.segmentation_yolo", argv),
                          label="Step 1 图像分割")
        self.summary_line.setText(tr("正在分割图片…"))
        self.run_commands([command], busy_label="正在加载模型并分割图片…")

    def on_finished(self, ok: bool, message: str) -> None:
        super().on_finished(ok, message)
        if not ok:
            self.summary_line.setText(tr("分割失败：{message}").format(message=message))
            return
        result = self._last_result
        total = result.get("images_total")
        processed = result.get("processed")
        failed = result.get("failed", 0)
        if total is not None:
            text = tr("已处理 {processed}/{total} 张图片").format(processed=processed, total=total)
            if failed:
                text += tr("（{failed} 张失败）").format(failed=failed)
            text += tr(" · 已生成 region_data.csv")
            self.summary_line.setText(text)
        self.window_ref.mark_step_complete(1)
        self.refresh_from_disk()
        self.window_ref.settings.push_recent(self.output_row.value())
        # 第一步刚生成的区域表直接填进第二步（第二步默认用的是软件内置基准表）
        generated = (self._last_result.get("outputs") or {}).get("csv")
        if generated and Path(generated).exists():
            page2 = getattr(self.window_ref, "pages", {}).get(2)
            if page2 is not None and hasattr(page2, "use_generated_region_table"):
                page2.use_generated_region_table(str(generated))
                self.window_ref.append_log(
                    tr("已把第一步生成的区域表填入第二步：{path}").format(path=generated)
                )

    def on_result(self, payload: dict) -> None:
        super().on_result(payload)
        outputs = payload.get("outputs", {})
        if self.output_row.value() and outputs.get("csv"):
            self.summary_line.setText(
                tr("分割完成，结果保存在 {path}").format(path=outputs["csv"])
            )

    # ------------------------------------------------------------------
    # 结果读取与展示
    # ------------------------------------------------------------------
    def refresh_from_disk(self) -> None:
        output_dir = self.output_row.value()
        if not output_dir:
            return
        csv_name = self.param_panel.values().get("csv_name") or "region_data.csv"
        csv_path = Path(output_dir) / csv_name
        if not csv_path.exists():
            self.summary_line.setText(
                tr("尚未在输出目录中找到 region_data.csv，请先运行分割。")
            )
            self.selector.setVisible(False)
            return
        try:
            self.region_data = RegionData(csv_path)
        except Exception as exc:  # noqa: BLE001 - 展示可读的错误
            self.summary_line.setText(tr("读取 region_data.csv 失败：{exc}").format(exc=exc))
            return
        current = self.selector.current()
        self.selector.set_samples(
            self.region_data.sample_ids(),
            current=current or None,
            note=tr("共 {count} 个样本 · {name}").format(
                count=len(self.region_data), name=csv_path.name
            ),
        )
        self.summary_line.setText(
            tr("已载入 {count} 个样本的结果 · {path}").format(
                count=len(self.region_data), path=csv_path
            )
        )
        self.set_header_status("ok", tr("结果已载入"))
        self.input_card.set_summary(
            tr("{count} 个样本 · {name} · ").format(
                count=len(self.region_data), name=csv_path.name
            )
            + f"{Path(self.input_row.value()).name}/"
        )
        # 「输入与输出」保持默认展开，用户想腾出高度可以自己点「收起输入」。
        self._update_sample(self.selector.current())

    def _on_sample_changed(self, sample_id: str) -> None:
        self._update_sample(sample_id)

    def _update_sample(self, sample_id: str) -> None:
        if not self.region_data or not sample_id:
            return
        sample = self.region_data.find(sample_id)
        if sample is None:
            return
        assets = collect_sample_assets(self.output_row.value(), sample, self.input_row.value())
        self.original_tile.set_image(assets.original)
        self.original_tile.set_caption(f"{sample.image_name}")

        for key, tile in self._tiles.items():
            region = next(r for r in P.PRIMARY_REGIONS if r.key == key)
            tile.set_image(assets.region_image(key))
            hex_color = normalize_hex(sample.text(region.color_col, ""))
            tile.set_color(hex_color)
            parts: list[str] = []
            area = sample.number(region.area_col)
            if area is not None:
                parts.append(f"{fmt_int(area)} px")
            pct = sample.number(region.pct_col) if region.pct_col else None
            if pct is not None:
                parts.append(tr("占上足 {pct:.2f}%").format(pct=pct))
            tile.set_detail(" · ".join(parts))

        deep_pct = sample.number("patterns_deep_pct") or 0.0
        nonpattern_pct = sample.number("nonpattern_pct") or 0.0
        self.share_bar.set_values(
            tr("深色斑纹"),
            deep_pct,
            normalize_hex(sample.text("patterns_deep_color", "#2A180B")),
            tr("非斑纹"),
            nonpattern_pct,
            normalize_hex(sample.text("epipodium_nonpattern_color", "#C9C6B7")),
        )

        rows = []
        for region in P.PRIMARY_REGIONS:
            area = sample.number(region.area_col)
            pct = sample.number(region.pct_col) if region.pct_col else None
            rows.append([
                region.label,
                fmt_int(area) if area is not None else "—",
                f"{pct:.2f}%" if pct is not None else "—",
                normalize_hex(sample.text(region.color_col, "")),
            ])
        self.detail_table.set_rows(rows)
        self.detail_table.set_alignment(1, Qt.AlignRight | Qt.AlignVCenter)
        self.detail_table.set_alignment(2, Qt.AlignRight | Qt.AlignVCenter)

        for key, box in self.metric_boxes.items():
            region = next(r for r in P.REGIONS if r.key == key)
            area = sample.number(region.area_col)
            pct = sample.number(region.pct_col) if region.pct_col else None
            box.set_value(
                f"{fmt_int(area)} px" if area is not None else "—",
                tr("占上足 {pct:.2f}%").format(pct=pct) if pct is not None else "",
            )

        self._populate_extras(sample)

    def _populate_extras(self, sample) -> None:
        while self.extra_layout.count():
            item = self.extra_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        assets = collect_sample_assets(self.output_row.value(), sample, self.input_row.value())
        for index, (name, path) in enumerate(assets.extras.items()):
            tile = ImageTile(name, self.extra_container, image_height=180)
            tile.set_image(path)
            self.extra_layout.addWidget(tile, 0, index)
            self.extra_layout.setColumnStretch(index, 1)

    def _toggle_extra(self) -> None:
        visible = self.extra_toggle.isChecked()
        self.extra_container.setVisible(visible)
        icons = {True: "chevron-down", False: "chevron-right"}
        from ..icons import icon
        from ..theme import COLORS

        self.extra_toggle.setIcon(icon(icons[visible], COLORS.text_muted, 15))

    # ------------------------------------------------------------------
    def _csv_path(self) -> Path | None:
        output_dir = self.output_row.value()
        if not output_dir:
            return None
        csv_name = self.param_panel.values().get("csv_name") or "region_data.csv"
        path = Path(output_dir) / csv_name
        return path if path.exists() else None

    def _open_csv(self) -> None:
        path = self._csv_path()
        if path:
            open_with_default_app(path)
        else:
            self.show_message("尚未生成", "当前输出目录中还没有 region_data.csv。", "warn")

    def _export_csv(self) -> None:
        path = self._csv_path()
        if not path:
            self.show_message("尚未生成", "请先运行图像分割。", "warn")
            return
        from PySide6.QtWidgets import QFileDialog

        target, _ = QFileDialog.getSaveFileName(self, tr("导出 region_data.csv"),
                                                str(Path.home() / path.name), "CSV (*.csv)")
        if not target:
            return
        # 大表用文件级拷贝，避免把整份 CSV 读进内存
        shutil.copyfile(path, target)
        self.show_message("导出完成", tr("已导出到：{target}").format(target=target))

    def activate(self) -> None:
        self._validate_rows()
        if not self.selector.current():
            self.refresh_from_disk()
