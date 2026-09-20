"""Step 3 页面：基于 Multi-ResNet 的颜色表型预测与准确性评估。"""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from ...core import params as P
from ...core import datastore
from ...core.dataio import EvaluationData, PredictionData, count_columns, read_table
from ...core.runner import Command, python_module_command
from ...core.utils import fmt_float, open_with_default_app
from ...i18n import tr
from .. import checks
from ..components import (
    Banner,
    Card,
    CollapsibleCard,
    DataTable,
    FieldRow,
    MetricBox,
    SampleSelector,
    ghost_button,
    hbox,
    primary_button,
    secondary_button,
    vbox,
)
from ..param_panel import ParamPanel
from .base import BasePage


class Step3Page(BasePage):
    step = 3
    icon_name = "brain-circuit"

    def __init__(self, window) -> None:
        super().__init__(window)
        self.predictions: PredictionData | None = None
        self.observed: dict[str, dict[str, float]] = {}
        self.evaluation: EvaluationData | None = None
        self._build_inputs()
        self.add_progress_card()
        self._build_results()
        self._build_footer()
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    def _build_inputs(self) -> None:
        settings = self.window_ref.settings
        card = CollapsibleCard(
            "输入与输出", "参考群体用于训练集成模型，候选群体用于预测颜色表型", self,
            icon="folder-open",
        )
        self.input_card = card

        self.ref_snp_row = FieldRow("参考群体 SNP", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                    placeholder="train_genotype_transposed_top2000.txt",
                                    tooltip="第一列为样本 ID，其余列为 SNP 基因型",
                                    icon="dna")
        self.ref_phe_row = FieldRow("参考 Lab 表型", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                    placeholder="new_train_lab_phe.txt",
                                    tooltip="需包含 L、a、b 三列，行顺序与参考 SNP 一致",
                                    icon="palette")
        self.cand_snp_row = FieldRow("候选群体 SNP", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                     placeholder="test_genotype_transposed_top2000.txt",
                                     tooltip="SNP 数量与顺序需与参考群体完全一致",
                                     icon="dna")
        self.true_row = FieldRow("观测表型（可选）", dialog="open_file", file_filter=checks.TEXT_FILTER,
                                 placeholder="test_lab_phe.txt（提供后自动评估准确率）", allow_reset=True,
                                 icon="target")
        self.output_row = FieldRow("输出目录", dialog="dir", placeholder="选择保存预测结果的目录",
                                   allow_reset=True, icon="folder-output")
        self.models_row = FieldRow("复用模型（可选）", dialog="dir",
                                   placeholder="留空表示按参数重新训练",
                                   tooltip="指向含 MTRN_model_*.h5 的目录可跳过训练，直接预测",
                                   icon="layers")

        for row in (self.ref_snp_row, self.ref_phe_row, self.cand_snp_row, self.true_row,
                    self.output_row, self.models_row):
            card.add_widget(row)

        for row in (self.true_row, self.models_row):
            clear = ghost_button("清空", "x")
            clear.clicked.connect(lambda _=False, target=row: (target.set_value(""), self.refresh_from_disk()))
            row.add_button(clear)

        actions = QWidget(card)
        actions_layout = hbox(actions, spacing=10)
        self.run_button = primary_button("开始预测", "play")
        self.run_button.clicked.connect(self.start_run)
        self.eval_button = secondary_button("仅重新评估", "refresh")
        self.eval_button.clicked.connect(self.start_evaluation_only)
        self.demo_button = secondary_button("内置数据", "wand-sparkles")
        self.demo_button.setToolTip(tr("把参考群体与候选群体的输入恢复成软件自带的内置数据"))
        self.demo_button.clicked.connect(self.fill_builtin)
        actions_layout.addWidget(self.run_button)
        actions_layout.addWidget(self.eval_button)
        actions_layout.addWidget(self.demo_button)
        actions_layout.addStretch(1)
        card.add_widget(actions)

        self.summary_line = QLabel("尚未运行表型预测")
        self.summary_line.setObjectName("HintText")
        card.add_widget(self.summary_line)
        self.eval_summary = QLabel("")
        self.eval_summary.setObjectName("HintText")
        card.add_widget(self.eval_summary)
        self.banner = Banner("", "info", card)
        self.banner.setVisible(False)
        card.add_widget(self.banner)

        self.add_card(card)

        self.param_panel = ParamPanel(
            [p for p in P.STEP3_PARAMS if p.advanced], self, title="高级参数（模型与训练设置）"
        )
        self.add_card(self.param_panel)

        self.ref_snp_row.set_value(settings.step3_ref_snp)
        self.ref_phe_row.set_value(settings.step3_ref_phe)
        self.cand_snp_row.set_value(settings.step3_cand_snp)
        self.true_row.set_value(settings.step3_true)
        self.output_row.set_value(settings.step3_output)
        self.output_row.set_default(settings.step3_output)
        self.models_row.set_value(settings.step3_models_dir)
        self._validate_rows()

    def fill_builtin(self) -> None:
        """用软件自带的内置数据填好这一页的输入（输出目录不动）。"""
        report = datastore.ensure_data()
        self.log_data_install(report)
        builtin = datastore.builtin_paths()
        self.ref_snp_row.set_value(str(builtin["step3_ref_snp"]))
        self.ref_phe_row.set_value(str(builtin["step3_ref_phe"]))
        self.cand_snp_row.set_value(str(builtin["step3_cand_snp"]))
        self.true_row.set_value(str(builtin["step3_true_phe"]))
        self.models_row.set_value(str(builtin["step3_models_dir"]))
        self._validate_rows()
        self.refresh_from_disk()
        self.summary_line.setText(
            tr("已使用软件自带的内置数据：参考群体 + 候选群体 + 已训练模型（可直接预测）")
        )

    def _validate_rows(self) -> None:
        self.ref_snp_row.validate(checks.check_asset)
        self.ref_phe_row.validate(checks.check_asset)
        self.cand_snp_row.validate(checks.check_asset)
        self.true_row.validate(checks.check_asset)
        self.output_row.validate(checks.check_dir)
        self.models_row.validate(
            lambda path: ("ok", tr("使用已有模型") if list(Path(path).glob("MTRN_model_*.h5"))
                          else tr("目录中没有 MTRN_model_*.h5"))
        )
        problems = []
        for row, label in (
            (self.ref_snp_row, "参考群体 SNP"),
            (self.ref_phe_row, "参考 Lab 表型"),
            (self.cand_snp_row, "候选群体 SNP"),
        ):
            if row.value() and not Path(row.value()).exists():
                problems.append(label)
        if problems:
            self.banner.set_state("warn", "文件不存在：" + "、".join(problems))
        else:
            self.banner.setVisible(False)

    # ------------------------------------------------------------------
    def _build_results(self) -> None:
        card = Card("预测结果", "预测值与观测值对比、以及整体预测准确性", self, icon="target")

        top = QWidget(card)
        top_layout = hbox(top, spacing=14)
        self.selector = SampleSelector("当前样本", top)
        self.selector.changed.connect(self._update_sample)
        self.observed_note = QLabel("")
        self.observed_note.setObjectName("FaintText")
        top_layout.addWidget(self.selector)
        top_layout.addWidget(self.observed_note)
        top_layout.addStretch(1)
        card.add_widget(top)

        metrics = QWidget(card)
        metrics_layout = QGridLayout(metrics)
        metrics_layout.setContentsMargins(0, 0, 0, 0)
        metrics_layout.setHorizontalSpacing(12)
        self.metric_boxes = {
            "samples": MetricBox("候选样本", metrics, icon="circle-user"),
            "snps": MetricBox("SNP 位点数", metrics, icon="dna"),
            "models": MetricBox("集成模型", metrics, icon="layers"),
            "matched": MetricBox("匹配样本", metrics, icon="target"),
        }
        for index, box in enumerate(self.metric_boxes.values()):
            metrics_layout.addWidget(box, 0, index)
            metrics_layout.setColumnStretch(index, 1)
        card.add_widget(metrics)

        tables = QWidget(card)
        tables_layout = QGridLayout(tables)
        tables_layout.setContentsMargins(0, 0, 0, 0)
        tables_layout.setHorizontalSpacing(16)
        tables_layout.setVerticalSpacing(14)

        self.pred_title = QLabel(tr("预测 Lab 结果"))
        self.pred_title.setObjectName("SectionTitle")
        self.pred_table = DataTable(["性状", "预测值"], tables)
        self.compare_title = QLabel(tr("预测 vs 观测"))
        self.compare_title.setObjectName("SectionTitle")
        self.compare_table = DataTable(["性状", "预测值", "观测值", "误差"], tables)
        self.accuracy_title = QLabel(tr("预测准确性（corr.py 输出）"))
        self.accuracy_title.setObjectName("SectionTitle")
        self.accuracy_table = DataTable(["性状", "Pearson r", "p-value", "MAE", "RMSE"], tables)

        left = QWidget(tables)
        left_layout = vbox(left, spacing=8)
        left_layout.addWidget(self.pred_title)
        left_layout.addWidget(self.pred_table)
        left_layout.addWidget(self.compare_title)
        left_layout.addWidget(self.compare_table)
        right = QWidget(tables)
        right_layout = vbox(right, spacing=8)
        right_layout.addWidget(self.accuracy_title)
        right_layout.addWidget(self.accuracy_table)
        self.accuracy_note = QLabel(
            tr("r 越接近 1 表示预测趋势越一致；MAE / RMSE 越小越好。")
            + tr("评估只使用预测文件与观测文件中都存在的样本。")
        )
        self.accuracy_note.setObjectName("FaintText")
        self.accuracy_note.setWordWrap(True)
        right_layout.addWidget(self.accuracy_note)
        right_layout.addStretch(1)

        tables_layout.addWidget(left, 0, 0)
        tables_layout.addWidget(right, 0, 1)
        tables_layout.setAlignment(left, Qt.AlignTop)
        tables_layout.setAlignment(right, Qt.AlignTop)
        tables_layout.setColumnStretch(0, 1)
        tables_layout.setColumnStretch(1, 1)
        card.add_widget(tables)

        self.add_card(card)

    def _build_footer(self) -> None:
        self.prev_button = secondary_button("上一步：颜色校正", "arrow-left")
        self.prev_button.clicked.connect(lambda: self.window_ref.go_to_step(2))
        self.export_compare_button = secondary_button("导出对比结果", "git-compare")
        self.export_compare_button.clicked.connect(self._export_comparison)
        self.export_button = secondary_button("导出预测结果", "download")
        self.export_button.clicked.connect(self._export_predictions)
        self.next_button = primary_button("下一步：模型解释", "arrow-right")
        self.next_button.clicked.connect(lambda: self.window_ref.go_to_step(4))
        self.add_footer_button(self.prev_button)
        self.add_footer_button(self.export_compare_button)
        self.add_footer_button(self.export_button)
        self.add_footer_button(self.next_button)

    # ------------------------------------------------------------------
    def collect_values(self) -> dict:
        values = {
            "ref_snp": self.ref_snp_row.value(),
            "ref_phe": self.ref_phe_row.value(),
            "cand_snp": self.cand_snp_row.value(),
            "output": self.output_row.value(),
        }
        values.update(self.param_panel.values())
        return values

    def _prediction_path(self) -> Path | None:
        candidate = self.cand_snp_row.value()
        output = self.output_row.value()
        if not candidate or not output:
            return None
        return Path(output) / f"{Path(candidate).stem}.pred_lab.txt"

    def start_run(self) -> None:
        values = self.collect_values()
        for key, label in (("ref_snp", "参考群体 SNP"), ("ref_phe", "参考 Lab 表型"),
                           ("cand_snp", "候选群体 SNP")):
            if not values.get(key) or not Path(values[key]).exists():
                self.show_message(
                    "缺少必要输入",
                    tr("请确认{label}存在：{value}").format(
                        label=tr(label), value=values.get(key) or tr("尚未选择")
                    ),
                    "error",
                )
                return
        if not values.get("output"):
            self.show_message("缺少输出目录", "请选择结果输出目录。", "warn")
            return
        Path(values["output"]).mkdir(parents=True, exist_ok=True)

        settings = self.window_ref.settings
        settings.step3_ref_snp = values["ref_snp"]
        settings.step3_ref_phe = values["ref_phe"]
        settings.step3_cand_snp = values["cand_snp"]
        settings.step3_true = self.true_row.value()
        settings.step3_output = values["output"]
        settings.step3_models_dir = values.get("models_dir") or ""

        argv = P.build_argv(P.STEP3_PARAMS, values)
        commands = [
            Command(python_module_command("genophe3d.pipeline.mtrn_resnet", ["--mode", "predict", *argv]),
                    label="Step 3 表型预测")
        ]
        observed = self.true_row.value()
        if observed and Path(observed).exists():
            pred_path = self._prediction_path()
            eval_argv = P.build_argv(P.STEP3_EVAL_PARAMS, {
                "prediction": str(pred_path),
                "true": observed,
                "output": values["output"],
            })
            commands.append(
                Command(python_module_command("genophe3d.pipeline.prediction_evaluation", eval_argv),
                        label="Step 3 预测准确性评估", optional=True)
            )
        self.summary_line.setText(tr("正在训练集成模型并预测…"))
        self.run_commands(commands, busy_label="正在训练 Multi-ResNet 集成模型…")

    def start_evaluation_only(self) -> None:
        observed = self.true_row.value()
        pred_path = self._prediction_path()
        if not observed or not Path(observed).exists():
            self.show_message("缺少观测表型", "请先选择观测表型文件（可选输入）。", "warn")
            return
        if not pred_path or not pred_path.exists():
            self.show_message("缺少预测结果",
                              tr("未找到预测文件：{path}").format(path=pred_path), "warn")
            return
        eval_argv = P.build_argv(P.STEP3_EVAL_PARAMS, {
            "prediction": str(pred_path),
            "true": observed,
            "output": self.output_row.value(),
        })
        command = Command(python_module_command("genophe3d.pipeline.prediction_evaluation", eval_argv),
                          label="Step 3 预测准确性评估")
        self.eval_summary.setText(tr("正在评估预测准确性…"))
        self.run_commands([command], busy_label="正在计算 r / MAE / RMSE…")

    def on_finished(self, ok: bool, message: str) -> None:
        super().on_finished(ok, message)
        if not ok:
            self.summary_line.setText(tr("表型预测失败：{message}").format(message=message))
            return
        samples = self._last_result.get("samples")
        if samples is not None:
            text = tr("预测完成：{samples} 个候选样本").format(samples=samples)
            if self._last_result.get("reused_models"):
                text += tr("（复用已训练模型）")
            self.summary_line.setText(text)
        matched = self._last_result.get("matched")
        if matched is not None:
            self.eval_summary.setText(
                tr("评估完成：{matched} 个样本匹配 · 已生成 prediction_evaluation_Lab.txt").format(
                    matched=matched)
            )
        self.window_ref.mark_step_complete(3)
        self.refresh_from_disk()

    # ------------------------------------------------------------------
    def refresh_from_disk(self) -> None:
        self._validate_rows()
        pred_path = self._prediction_path()
        if not pred_path or not pred_path.exists():
            self.summary_line.setText(tr("尚未找到预测结果文件，请先运行表型预测。"))
            return
        try:
            self.predictions = PredictionData(pred_path)
        except Exception as exc:  # noqa: BLE001
            self.summary_line.setText(tr("读取预测结果失败：{exc}").format(exc=exc))
            return

        samples = self.predictions.sample_ids()
        current = self.selector.current()
        self.selector.set_samples(samples, current=current or None,
                                  note=tr("共 {count} 个样本 · {name}").format(
                                      count=len(samples), name=pred_path.name))
        self.summary_line.setText(
            tr("已载入 {count} 个预测结果 · {path}").format(count=len(samples), path=pred_path))
        self.metric_boxes["samples"].set_value(f"{len(samples)}", pred_path.name)
        snp_columns = count_columns(self.cand_snp_row.value()) if self.cand_snp_row.value() else None
        self.metric_boxes["snps"].set_value(
            f"{snp_columns - 1:,}" if snp_columns and snp_columns > 1 else "—",
            tr("与参考群体一致的位点数"),
        )
        models_dir = self.models_row.value()
        if models_dir and Path(models_dir).exists():
            model_count = len(list(Path(models_dir).glob("MTRN_model_*.h5")))
            if model_count:
                self.metric_boxes["models"].set_value(f"{model_count}", tr("复用已有模型"))
        else:
            self.metric_boxes["models"].set_value(
                f"{self.param_panel.values().get('n_models', '—')}", tr("按参数训练")
            )

        self._load_observed()
        self._load_evaluation()
        self.set_header_status("ok", tr("结果已载入"))
        self.input_card.set_summary(tr("{count} 个样本 · {name}").format(
            count=len(samples), name=pred_path.name))
        # 「输入与输出」保持默认展开，用户想腾出高度可以自己点「收起输入」。
        self._update_sample(self.selector.current())

    def _load_observed(self) -> None:
        self.observed = {}
        path = self.true_row.value()
        if not path or not Path(path).exists():
            self.observed_note.setText(tr("未提供观测表型，仅显示预测值"))
            self.compare_title.setVisible(False)
            self.compare_table.setVisible(False)
            return
        try:
            frame = read_table(path)
            id_column = "ID" if "ID" in frame.columns else str(frame.columns[0])
            for _, row in frame.iterrows():
                try:
                    self.observed[str(row[id_column])] = {
                        "L": float(row["L"]), "a": float(row["a"]), "b": float(row["b"]),
                    }
                except (KeyError, TypeError, ValueError):
                    continue
        except Exception as exc:  # noqa: BLE001
            self.observed_note.setText(tr("观测表型读取失败：{exc}").format(exc=exc))
            return
        self.observed_note.setText(
            tr("观测表型已载入：{count} 个样本").format(count=len(self.observed)))
        self.compare_title.setVisible(True)
        self.compare_table.setVisible(True)

    def _load_evaluation(self) -> None:
        self.evaluation = None
        output = self.output_row.value()
        if not output:
            return
        path = Path(output) / "prediction_evaluation_Lab.txt"
        if not path.exists():
            self.accuracy_table.set_rows([
                ["L*", "—", "—", "—", "—"],
                ["a*", "—", "—", "—", "—"],
                ["b*", "—", "—", "—", "—"],
            ])
            self.accuracy_note.setText(
                tr("尚无评估结果。选择观测表型后点击『仅重新评估』（或直接开始预测）即可生成 ")
                + "prediction_evaluation_Lab.txt。"
            )
            return
        try:
            self.evaluation = EvaluationData(path)
        except Exception:  # noqa: BLE001
            self.evaluation = None
            return
        rows = []
        for item in self.evaluation.rows:
            rows.append([
                item.trait, fmt_float(item.r, 4), fmt_float(item.p, 3),
                fmt_float(item.MAE, 3), fmt_float(item.RMSE, 3),
            ])
        self.accuracy_table.set_rows(rows)
        self.accuracy_note.setText(
            tr("r 越接近 1 表示预测趋势越一致；MAE / RMSE 越小越好。")
            + tr("评估只使用预测文件与观测文件中都存在的样本。")
        )
        for column in (1, 2, 3, 4):
            self.accuracy_table.set_alignment(column, Qt.AlignRight | Qt.AlignVCenter)
        if self._last_result.get("matched") is None:
            self.eval_summary.setText(tr("评估结果已载入 · {name}").format(name=path.name))
        matched = self._last_result.get("matched")
        self.metric_boxes["matched"].set_value(
            f"{matched}" if matched is not None else "—", tr("预测与观测匹配样本")
        )

    def _update_sample(self, sample_id: str) -> None:
        if not self.predictions or not sample_id:
            return
        record = self.predictions.find(sample_id)
        if record is None:
            return
        self.pred_title.setText(tr("{sample} — 预测 Lab 结果").format(sample=sample_id))
        self.pred_table.set_rows([
            ["L*", fmt_float(record.L, 2)],
            ["a*", fmt_float(record.a, 2)],
            ["b*", fmt_float(record.b, 2)],
        ])
        self.pred_table.set_alignment(1, Qt.AlignRight | Qt.AlignVCenter)

        observed = self.observed.get(sample_id)
        self.compare_title.setText(tr("{sample} — 预测 vs 观测").format(sample=sample_id))
        if observed:
            rows = []
            for name, pred_value, true_key in (("L*", record.L, "L"), ("a*", record.a, "a"), ("b*", record.b, "b")):
                true_value = observed.get(true_key)
                error = None if (pred_value is None or true_value is None) else pred_value - true_value
                rows.append([
                    name, fmt_float(pred_value, 2), fmt_float(true_value, 2),
                    f"{error:+.2f}" if error is not None else "—",
                ])
            self.compare_table.set_rows(rows)
            for column in (1, 2, 3):
                self.compare_table.set_alignment(column, Qt.AlignRight | Qt.AlignVCenter)
            self.compare_table.setVisible(True)
        else:
            self.compare_table.setVisible(False)

    # ------------------------------------------------------------------
    def _export_predictions(self) -> None:
        path = self._prediction_path()
        if not path or not path.exists():
            self.show_message("尚未生成", "请先运行表型预测。", "warn")
            return
        self._save_copy(path, "导出预测结果")

    def _export_comparison(self) -> None:
        path = self._prediction_path()
        if not path or not path.exists():
            self.show_message("尚未生成", "请先运行表型预测。", "warn")
            return
        if not self.observed:
            self.show_message("缺少观测表型", "未选择观测表型文件，无法生成对比结果。", "warn")
            return
        import pandas as pd
        from PySide6.QtWidgets import QFileDialog

        rows = []
        for record in self.predictions.records if self.predictions else []:
            observed = self.observed.get(record.sample_id)
            rows.append({
                "ID": record.sample_id,
                "L_pred": record.L, "a_pred": record.a, "b_pred": record.b,
                "L_true": observed["L"] if observed else None,
                "a_true": observed["a"] if observed else None,
                "b_true": observed["b"] if observed else None,
            })
        target, _ = QFileDialog.getSaveFileName(
            self, tr("导出对比结果"), str(Path.home() / "prediction_comparison.csv"),
            "CSV (*.csv);;TSV (*.tsv)"
        )
        if not target:
            return
        frame = pd.DataFrame(rows)
        separator = "\t" if str(target).lower().endswith(".tsv") else ","
        frame.to_csv(target, sep=separator, index=False)
        self.show_message("导出完成", tr("已导出到：{target}").format(target=target))
        open_with_default_app(target)

    def _save_copy(self, source: Path, title: str) -> None:
        from PySide6.QtWidgets import QFileDialog

        target, _ = QFileDialog.getSaveFileName(self, tr(title), str(Path.home() / source.name),
                                                tr("文本 (*.txt *.tsv *.csv);;所有文件 (*)"))
        if target:
            shutil.copyfile(source, target)
            self.show_message("导出完成", tr("已导出到：{target}").format(target=target))

    def activate(self) -> None:
        self._validate_rows()
        if not self.selector.current():
            self.refresh_from_disk()
