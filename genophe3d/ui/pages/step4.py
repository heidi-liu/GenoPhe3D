"""Step 4 页面：SHAP 贡献分析、SNP 重要性排序与 GWAS 可视化。"""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QWidget

from ...core import params as P
from ...core import datastore
from ...core.dataio import ShapTable
from ...core.runner import Command, python_module_command
from ...core.utils import reveal_in_file_manager
from ...i18n import tr, tr_join
from .. import checks
from ..icons import pixmap
from ..components import (
    Banner,
    Card,
    CollapsibleCard,
    DataTable,
    FieldRow,
    ImageTile,
    MetricBox,
    ghost_button,
    hbox,
    primary_button,
    secondary_button,
)
from ..param_panel import ParamPanel
from ..theme import COLORS
from .base import BasePage

TRAITS = (
    ("abs_SHAP_L", "L*（明度）"),
    ("abs_SHAP_a", "a*（红—绿）"),
    ("abs_SHAP_b", "b*（黄—蓝）"),
    ("abs_SHAP_overall", "Overall（综合）"),
)

TRAIT_FILES = {
    "abs_SHAP_L": "shap_snp_importance_L_sorted.tsv",
    "abs_SHAP_a": "shap_snp_importance_a_sorted.tsv",
    "abs_SHAP_b": "shap_snp_importance_b_sorted.tsv",
    "abs_SHAP_overall": "shap_snp_importance_overall_sorted.tsv",
}

REGION_LABELS = {
    "pedalsole": "足底",
    "pedal_margins": "唇边",
    "epipodium": "上足整体",
    "patterns_deep": "上足深色斑纹",
    "epipodium_nonpattern": "上足非斑纹",
}


class Step4Page(BasePage):
    step = 4
    icon_name = "chart-network"

    def __init__(self, window) -> None:
        super().__init__(window)
        self.shap_table: ShapTable | None = None
        self._build_inputs()
        self.add_progress_card()
        self._build_results()
        self._build_footer()
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    def _build_inputs(self) -> None:
        settings = self.window_ref.settings
        card = CollapsibleCard(
            "输入与输出",
            "复用训练好的集成模型计算 SHAP 贡献，并生成热图、柱状图与 Manhattan 图",
            self,
            icon="folder-open",
        )
        self.input_card = card

        self.ref_snp_row = FieldRow("参考群体 SNP", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                    placeholder="train_genotype_transposed_top2000.txt",
                                    tooltip="与训练模型时使用的基因型文件必须完全一致",
                                    icon="dna")
        self.ref_phe_row = FieldRow("参考 Lab 表型", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                    placeholder="new_train_lab_phe.txt",
                                    tooltip="该文件决定解释哪一个颜色表型（区域）",
                                    icon="palette")
        self.output_row = FieldRow("输出目录", dialog="dir", placeholder="选择保存图件与解释结果的目录",
                                   allow_reset=True, icon="folder-output")
        self.models_row = FieldRow("模型目录", dialog="dir",
                                   placeholder="留空使用结果输出目录",
                                   tooltip="包含 MTRN_model_*.h5 的目录；没有模型时会现场训练",
                                   icon="layers")
        self.gwas_row = FieldRow("GWAS 结果（可选）", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                 placeholder="pedalsole_b_final_model.assoc.txt",
                                 tooltip="提供后才会绘制 Manhattan 图，并用红色高亮 SHAP 重要位点",
                                 icon="git-graph")
        self.shap_row = FieldRow("SHAP 重要性表", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                 placeholder="shap_snp_importance_b_sorted.tsv",
                                 tooltip="用于绘图的 SNP 重要性表；按下方性状自动定位",
                                 icon="table")

        for row in (self.ref_snp_row, self.ref_phe_row, self.output_row, self.models_row,
                    self.gwas_row, self.shap_row):
            card.add_widget(row)

        for row in (self.models_row, self.gwas_row):
            clear = ghost_button("清空", "x")
            clear.clicked.connect(lambda _=False, target=row: (target.set_value(""), self.refresh_from_disk()))
            row.add_button(clear)

        selectors = QWidget(card)
        selectors_layout = hbox(selectors, spacing=14)
        selectors_icon = QLabel(selectors)
        selectors_icon.setFixedSize(16, 16)
        selectors_icon.setAlignment(Qt.AlignCenter)
        selectors_icon.setPixmap(pixmap("list-filter", 16, COLORS.text_faint))
        region_label = QLabel(tr("表型区域"))
        region_label.setObjectName("FieldLabel")
        self.region_combo = QComboBox(selectors)
        self.region_combo.addItems([tr(label) for label in REGION_LABELS.values()])
        trait_label = QLabel(tr("性状 / 指标"))
        trait_label.setObjectName("FieldLabel")
        self.trait_combo = QComboBox(selectors)
        for key, title in TRAITS:
            self.trait_combo.addItem(tr(title), key)
        self.trait_combo.setCurrentIndex(2)  # 默认 b*（本项目 GWAS 表型）
        self.trait_combo.currentIndexChanged.connect(self._on_trait_changed)
        self.region_combo.currentIndexChanged.connect(lambda _=0: self.refresh_from_disk())
        selectors_layout.addWidget(selectors_icon)
        selectors_layout.addWidget(region_label)
        selectors_layout.addWidget(self.region_combo)
        selectors_layout.addSpacing(16)
        selectors_layout.addWidget(trait_label)
        selectors_layout.addWidget(self.trait_combo)
        selectors_layout.addStretch(1)
        card.add_widget(selectors)

        mode_row = QWidget(card)
        mode_layout = hbox(mode_row, spacing=12)
        mode_icon = QLabel(mode_row)
        mode_icon.setFixedSize(16, 16)
        mode_icon.setAlignment(Qt.AlignCenter)
        mode_icon.setPixmap(pixmap("sliders-horizontal", 16, COLORS.text_faint))
        mode_label = QLabel(tr("运行模式"))
        mode_label.setObjectName("FieldLabel")
        self.mode_combo = QComboBox(mode_row)
        self.mode_combo.addItems([
            tr("使用已有 SHAP 结果（快速 · 仅绘图）"),
            tr("重新计算 SHAP（基于集成模型 · 耗时）"),
        ])
        mode_layout.addWidget(mode_icon)
        mode_layout.addWidget(mode_label)
        mode_layout.addWidget(self.mode_combo)
        mode_layout.addStretch(1)
        card.add_widget(mode_row)

        actions = QWidget(card)
        actions_layout = hbox(actions, spacing=10)
        self.run_button = primary_button("运行解释", "play")
        self.run_button.clicked.connect(self.start_run)
        self.demo_button = secondary_button("内置数据", "wand-sparkles")
        self.demo_button.setToolTip(
            tr("把模型、SHAP 表与 GWAS 输入恢复成软件自带的内置数据")
        )
        self.demo_button.clicked.connect(self.fill_builtin)
        self.open_output_button = secondary_button("打开结果目录", "folder-open")
        self.open_output_button.clicked.connect(
            lambda: reveal_in_file_manager(self.output_row.value())
        )
        actions_layout.addWidget(self.run_button)
        actions_layout.addWidget(self.demo_button)
        actions_layout.addWidget(self.open_output_button)
        actions_layout.addStretch(1)
        card.add_widget(actions)

        self.summary_line = QLabel("尚未运行模型解释")
        self.summary_line.setObjectName("HintText")
        card.add_widget(self.summary_line)
        self.banner = Banner("", "info", card)
        self.banner.setVisible(False)
        card.add_widget(self.banner)

        self.add_card(card)

        self.shap_panel = ParamPanel(
            [p for p in P.STEP4_PARAMS if p.advanced and p.group in {"SHAP", "模型"}],
            self, title="高级参数（SHAP 计算）",
        )
        self.add_card(self.shap_panel)

        self.plot_panel = ParamPanel(
            list(P.PLOT_PARAMS), self, title="高级参数（图件绘制）",
        )
        self.add_card(self.plot_panel)

        self.ref_snp_row.set_value(settings.step4_ref_snp)
        self.ref_phe_row.set_value(settings.step4_ref_phe)
        self.output_row.set_value(settings.step4_output)
        self.output_row.set_default(settings.step4_output)
        self.models_row.set_value(settings.step4_models_dir)
        self.gwas_row.set_value(settings.step4_gwas)
        self.shap_row.set_value(settings.step4_shap_table)
        self._validate_rows()

    def fill_builtin(self) -> None:
        """用软件自带的内置数据填好这一页的输入（输出目录不动）。"""
        report = datastore.ensure_data()
        self.log_data_install(report)
        builtin = datastore.builtin_paths()
        self.ref_snp_row.set_value(str(builtin["step3_ref_snp"]))
        self.ref_phe_row.set_value(str(builtin["step3_ref_phe"]))
        self.models_row.set_value(str(builtin["step3_models_dir"]))
        self.gwas_row.set_value(str(builtin["step4_gwas"]))
        self.shap_row.set_value(str(builtin["step4_shap_table"]))
        self.mode_combo.setCurrentIndex(0)  # 使用已有 SHAP 结果（仅绘图）
        self._validate_rows()
        self.refresh_from_disk()
        self.summary_line.setText(
            tr("已使用软件自带的内置数据：示例 SHAP 表 + 抽样 GWAS 结果（可直接绘图）")
        )

    def _validate_rows(self) -> None:
        self.ref_snp_row.validate(checks.check_asset)
        self.ref_phe_row.validate(checks.check_asset)
        self.output_row.validate(checks.check_dir)
        self.models_row.validate(
            lambda path: ("ok", tr("找到 {count} 个模型").format(
                count=len(list(Path(path).glob("MTRN_model_*.h5")))))
        )
        self.gwas_row.validate(checks.check_asset)
        self.shap_row.validate(checks.check_asset)

    def _on_trait_changed(self) -> None:
        trait = self.trait_combo.currentData()
        plot_values = self.plot_panel.values()
        plot_values["heatmap_rank_by"] = trait
        plot_values["bar_metric"] = trait
        plot_values["highlight_metric"] = trait
        self.plot_panel.set_values(plot_values)
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    def _build_results(self) -> None:
        card = Card("模型解释结果", "SHAP 贡献热图、Top SNP 柱状图与 GWAS Manhattan 图", self,
                    icon="chart-network")

        metrics = QWidget(card)
        metrics_layout = QGridLayout(metrics)
        metrics_layout.setContentsMargins(0, 0, 0, 0)
        metrics_layout.setHorizontalSpacing(12)
        self.metric_boxes = {
            "snps": MetricBox("位点数", metrics, icon="dna"),
            "explained": MetricBox("解释样本数", metrics, icon="circle-user"),
            "models": MetricBox("集成模型", metrics, icon="layers"),
            "figures": MetricBox("已生成图件", metrics, icon="images"),
        }
        for index, box in enumerate(self.metric_boxes.values()):
            metrics_layout.addWidget(box, 0, index)
            metrics_layout.setColumnStretch(index, 1)
        card.add_widget(metrics)

        figures = QWidget(card)
        figures_layout = QGridLayout(figures)
        figures_layout.setContentsMargins(0, 0, 0, 0)
        figures_layout.setHorizontalSpacing(14)
        figures_layout.setVerticalSpacing(14)
        self.heatmap_tile = ImageTile("SHAP 贡献热图", figures, image_height=320, icon="grid-3x3")
        self.bar_tile = ImageTile("Top SNP 柱状图", figures, image_height=320, icon="chart-column")
        self.manhattan_tile = ImageTile("GWAS Manhattan 图", figures, image_height=300,
                                        icon="chart-network")
        figures_layout.addWidget(self.heatmap_tile, 0, 0)
        figures_layout.addWidget(self.bar_tile, 0, 1)
        figures_layout.addWidget(self.manhattan_tile, 1, 0, 1, 2)
        figures_layout.setColumnStretch(0, 1)
        figures_layout.setColumnStretch(1, 1)
        card.add_widget(figures)

        table_row = QWidget(card)
        table_row_layout = hbox(table_row, spacing=8)
        table_icon = QLabel(table_row)
        table_icon.setFixedSize(16, 16)
        table_icon.setAlignment(Qt.AlignCenter)
        table_icon.setPixmap(pixmap("list-filter", 16, COLORS.primary))
        table_title = QLabel(tr("SNP 重要性排序（Top 30）"), table_row)
        table_title.setObjectName("SectionTitle")
        table_row_layout.addWidget(table_icon)
        table_row_layout.addWidget(table_title)
        table_row_layout.addStretch(1)
        card.add_widget(table_row)
        self.snp_table = DataTable(
            ["SNP", "|SHAP| L*", "|SHAP| a*", "|SHAP| b*", "|SHAP| Overall"], card
        )
        self.snp_table.set_column_widths([-1, 150, 150, 150, 180])
        card.add_widget(self.snp_table)

        self.add_card(card)

    def _build_footer(self) -> None:
        self.prev_button = secondary_button("上一步：表型预测", "arrow-left")
        self.prev_button.clicked.connect(lambda: self.window_ref.go_to_step(3))
        self.export_button = secondary_button("导出图件", "download")
        self.export_button.clicked.connect(self._export_figures)
        self.finish_button = primary_button("完成分析", "check-check")
        self.finish_button.clicked.connect(self._finish)
        self.add_footer_button(self.prev_button)
        self.add_footer_button(self.export_button)
        self.add_footer_button(self.finish_button)

    # ------------------------------------------------------------------
    def _trait_key(self) -> str:
        return self.trait_combo.currentData() or "abs_SHAP_b"

    def _shap_path(self) -> Path | None:
        output = self.output_row.value()
        if not output:
            return None
        derived = Path(output) / TRAIT_FILES[self._trait_key()]
        if derived.exists():
            return derived
        explicit = self.shap_row.value()
        if explicit and Path(explicit).exists():
            return Path(explicit)
        return derived

    def _figure_paths(self) -> dict[str, Path]:
        output = self.output_row.value()
        if not output:
            return {}
        folder = Path(output)
        return {
            "heatmap": folder / "shap_heatmap.png",
            "bar": folder / "shap_bar.png",
            "manhattan": folder / "manhattan.png",
        }

    def collect_values(self) -> dict:
        values = {
            "ref_snp": self.ref_snp_row.value(),
            "ref_phe": self.ref_phe_row.value(),
            "output": self.output_row.value(),
        }
        values.update(self.shap_panel.values())
        return values

    def start_run(self) -> None:
        values = self.collect_values()
        output = values.get("output")
        if not output:
            self.show_message("缺少输出目录", "请选择结果输出目录。", "warn")
            return
        Path(output).mkdir(parents=True, exist_ok=True)
        recompute = self.mode_combo.currentIndex() == 1
        shap_path = self._shap_path()

        commands: list[Command] = []
        if recompute:
            for key, label in (("ref_snp", "参考群体 SNP"), ("ref_phe", "参考 Lab 表型")):
                if not values.get(key) or not Path(values[key]).exists():
                    self.show_message("缺少必要输入",
                                      tr("请确认{label}存在。").format(label=tr(label)), "error")
                    return
            argv = P.build_argv(P.STEP4_PARAMS, values)
            commands.append(
                Command(python_module_command("genophe3d.pipeline.mtrn_resnet", ["--mode", "explain", *argv]),
                        label="Step 4 SHAP 计算")
            )
        elif not shap_path or not shap_path.exists():
            wanted = shap_path.name if shap_path else tr("SHAP 重要性表")
            self.show_message(
                "缺少 SHAP 结果",
                tr("未找到 {wanted}。\n").format(wanted=wanted)
                + tr("请先切换到『重新计算 SHAP』模式，或在高级参数中指定已有表格。"),
                "warn",
            )
            return

        commands.extend(self._plot_commands(shap_path))
        settings = self.window_ref.settings
        settings.step4_ref_snp = values.get("ref_snp", "")
        settings.step4_ref_phe = values.get("ref_phe", "")
        settings.step4_output = output
        settings.step4_models_dir = values.get("models_dir", "")
        settings.step4_gwas = self.gwas_row.value()
        settings.step4_shap_table = str(shap_path) if shap_path else ""
        self.summary_line.setText(tr("正在计算 SHAP 贡献并绘图…"))
        self.run_commands(commands, busy_label="准备模型解释…")

    def _plot_commands(self, shap_path: Path | None) -> list[Command]:
        output = self.output_row.value()
        if not shap_path or not output:
            return []
        plot_values = self.plot_panel.values()
        gwas = self.gwas_row.value()
        commands: list[Command] = []
        if gwas and Path(gwas).exists():
            argv = [
                "all",
                "--shap", str(shap_path),
                "--gwas", str(gwas),
                "--out-dir", str(output),
            ]
            for param in P.PLOT_PARAMS:
                argv.extend(param.to_argv(plot_values.get(param.key)))
            commands.append(
                Command(python_module_command("genophe3d.pipeline.interpretation_plots", argv),
                        label="Step 4 图件绘制")
            )
            return commands

        heatmap_argv = [
            "heatmap",
            "--shap", str(shap_path),
            "--output", str(Path(output) / "shap_heatmap.png"),
            "--rank-by", str(plot_values.get("heatmap_rank_by", "abs_SHAP_b")),
            "--top-n", str(int(plot_values.get("heatmap_top_n", 11))),
            "--scale", str(plot_values.get("heatmap_scale", "column")),
            "--dpi", str(int(plot_values.get("dpi", 300))),
        ]
        bar_argv = [
            "bar",
            "--shap", str(shap_path),
            "--output", str(Path(output) / "shap_bar.png"),
            "--metric", str(plot_values.get("bar_metric", "abs_SHAP_overall")),
            "--top-n", str(int(plot_values.get("bar_top_n", 10))),
            "--dpi", str(int(plot_values.get("dpi", 300))),
        ]
        if plot_values.get("bar_normalize"):
            bar_argv.append("--normalize")
        commands.append(
            Command(python_module_command("genophe3d.pipeline.interpretation_plots", heatmap_argv),
                    label="Step 4 SHAP 热图")
        )
        commands.append(
            Command(python_module_command("genophe3d.pipeline.interpretation_plots", bar_argv),
                    label="Step 4 Top SNP 柱状图")
        )
        return commands

    def on_finished(self, ok: bool, message: str) -> None:
        super().on_finished(ok, message)
        if not ok:
            self.summary_line.setText(tr("模型解释失败：{message}").format(message=message))
            return
        explained = self._last_result.get("samples_explained")
        if explained is not None:
            self.summary_line.setText(
                tr("SHAP 计算完成：解释 {explained} 个样本").format(explained=explained))
        else:
            outputs = self._last_result.get("outputs")
            if outputs:
                self.summary_line.setText(
                    tr("图件生成完成：{count} 个输出文件").format(count=len(outputs)))
        self.window_ref.mark_step_complete(4)
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    def refresh_from_disk(self) -> None:
        self._validate_rows()
        shap_path = self._shap_path()
        # 自动找到的表格只用于内部读取，不写回输入框（输入框保持用户自己填的内容）
        figures = self._figure_paths()

        self.shap_table = None
        if shap_path and shap_path.exists():
            try:
                self.shap_table = ShapTable(shap_path, top=30)
            except Exception as exc:  # noqa: BLE001
                self.summary_line.setText(tr("读取 SHAP 表失败：{exc}").format(exc=exc))

        if self.shap_table:
            self.metric_boxes["snps"].set_value(f"{self.shap_table.n_snps:,}", shap_path.name)
            rows = []
            for item in self.shap_table.top:
                rows.append([
                    item.snp,
                    _fmt_shap(item.values.get("abs_SHAP_L")),
                    _fmt_shap(item.values.get("abs_SHAP_a")),
                    _fmt_shap(item.values.get("abs_SHAP_b")),
                    _fmt_shap(item.values.get("abs_SHAP_overall")),
                ])
            self.snp_table.set_rows(rows)
            for column in range(1, 5):
                self.snp_table.set_alignment(column, Qt.AlignRight | Qt.AlignVCenter)
            if not self.summary_line.text().startswith(tr("SHAP 计算完成")):
                self.summary_line.setText(
                    tr("已载入 SNP 重要性表 · {name}").format(name=shap_path.name))
            self.set_header_status("ok", tr("结果已载入"))
            self.input_card.set_summary(
                tr("{count} 个位点 · {name}").format(
                    count=f"{self.shap_table.n_snps:,}", name=shap_path.name)
            )
        elif not self.summary_line.text().startswith(tr("模型解释失败")):
            self.summary_line.setText(
                tr("尚未找到 SHAP 重要性表；可切换到『重新计算 SHAP』或指定已有表格。")
            )

        # 图件
        for key, tile in (("heatmap", self.heatmap_tile), ("bar", self.bar_tile),
                          ("manhattan", self.manhattan_tile)):
            path = figures.get(key)
            tile.set_image(path if path and path.exists() else None)
            tile.set_caption(path.name if path and path.exists() else tr("尚未生成"))
        generated = sum(1 for path in figures.values() if path.exists())
        self.metric_boxes["figures"].set_value(f"{generated}/3", tr("热图 / 柱状图 / Manhattan"))

        models_dir = self.models_row.value() or self.output_row.value()
        if models_dir and Path(models_dir).exists():
            count = len(list(Path(models_dir).glob("MTRN_model_*.h5")))
            self.metric_boxes["models"].set_value(f"{count}" if count else "—", "MTRN_model_*.h5")

        shap_values = self.shap_panel.values()
        n_explain = int(shap_values.get("n_explain") or 0)
        self.metric_boxes["explained"].set_value(
            tr("全部样本") if n_explain <= 0 else f"{n_explain}", tr("上次运行的设置")
        )

    # ------------------------------------------------------------------
    def _export_figures(self) -> None:
        figures = {key: path for key, path in self._figure_paths().items() if path.exists()}
        if not figures:
            self.show_message("尚未生成", "当前还没有可导出的图件。", "warn")
            return
        from PySide6.QtWidgets import QFileDialog

        folder = QFileDialog.getExistingDirectory(self, tr("选择导出目录"), str(Path.home()))
        if not folder:
            return
        target_dir = Path(folder)
        exported = []
        for path in figures.values():
            target = target_dir / path.name
            shutil.copyfile(path, target)
            exported.append(target.name)
        self.show_message("导出完成", tr("已导出：") + tr_join(exported))
        reveal_in_file_manager(target_dir)

    def _finish(self) -> None:
        output = self.output_row.value()
        if output:
            reveal_in_file_manager(output)
        self.show_message(
            "分析完成",
            tr("GenoPhe3D 四步分析已全部完成。\n")
            + tr("结果目录：") + (output or tr("未设置")),
            "info",
        )

    def activate(self) -> None:
        self._validate_rows()
        self.refresh_from_disk()


def _fmt_shap(value: float | None) -> str:
    if value is None:
        return "—"
    if value == 0:
        return "0"
    if abs(value) < 0.001:
        return f"{value:.2e}"
    return f"{value:.4f}"
