"""四步分析流程的完整参数定义。

界面中的"高级参数"面板、命令行拼装、参数校验、配置文件默认值都来自这里，
保证「界面可调参数」与「脚本命令行参数」完全一致，不会出现界面漏参数的情况。

每一条 :class:`Param` 描述一个命令行开关：类型、默认值、取值范围、帮助文本，
以及它在界面上属于哪一个分组。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

ParamValue = Any


@dataclass(frozen=True)
class Param:
    """单个命令行参数的声明式描述。"""

    key: str
    cli: str
    label: str
    kind: str  # int / float / str / bool / choice / multi / path / dir / save
    default: ParamValue = None
    help: str = ""
    group: str = "高级参数"
    choices: Sequence[str] = ()
    minimum: float | None = None
    maximum: float | None = None
    decimals: int = 3
    step: float = 1.0
    suffix: str = ""
    dialog_filter: str = "所有文件 (*)"
    advanced: bool = True
    optional: bool = False  # 允许留空（不传给脚本）
    multi_separator: str = " "

    def coerce(self, value: ParamValue) -> ParamValue:
        """把界面值转换为脚本可接受的类型。"""
        if value is None or value == "":
            return None
        if self.kind == "int":
            return int(float(value))
        if self.kind == "float":
            return float(value)
        if self.kind == "bool":
            return bool(value)
        if self.kind == "multi":
            if isinstance(value, (list, tuple)):
                return [str(v).strip() for v in value if str(v).strip()]
            return [part for part in str(value).replace(",", " ").split() if part]
        return str(value)

    def to_argv(self, value: ParamValue) -> list[str]:
        """生成命令行片段；返回空列表表示该参数不参与本次命令。"""
        if self.kind == "bool":
            return [self.cli] if value else []
        if value is None or value == "":
            return []
        if self.kind == "float":
            return [self.cli, _format_float(float(value), self.decimals)]
        if self.kind == "int":
            return [self.cli, str(int(float(value)))]
        if self.kind == "multi":
            items = self.coerce(value) or []
            return [self.cli, *items] if items else []
        return [self.cli, str(value)]


def _format_float(value: float, decimals: int) -> str:
    text = f"{value:.{max(0, decimals)}f}".rstrip("0").rstrip(".")
    return text if text else "0"


def build_argv(params: Sequence[Param], values: dict[str, ParamValue]) -> list[str]:
    """按声明顺序把参数字典转换为命令行列表。"""
    argv: list[str] = []
    for param in params:
        if param.key not in values:
            continue
        argv.extend(param.to_argv(values[param.key]))
    return argv


def with_defaults(params: Sequence[Param], overrides: dict[str, ParamValue] | None = None) -> dict[str, ParamValue]:
    """合并默认值与用户覆盖值。"""
    values: dict[str, ParamValue] = {p.key: p.default for p in params}
    if overrides:
        for key, value in overrides.items():
            if key in values:
                values[key] = value
    return values


def by_key(params: Sequence[Param]) -> dict[str, Param]:
    return {p.key: p for p in params}


# ---------------------------------------------------------------------------
# Step 1 图像分割（AbaloneYOLO 参数全集）
# ---------------------------------------------------------------------------

STEP1_PARAMS: tuple[Param, ...] = (
    Param("input_dir", "-i", "图像文件夹", "dir", None,
          "待分析的鲍鱼腹面照片目录；程序只读取符合文件名模式与扩展名的图片。", "输入输出",
          advanced=False),
    Param("output_dir", "-o", "输出目录", "dir", None,
          "分割图片、颜色色块与 region_data.csv 的保存目录，不存在时自动创建。", "输入输出",
          advanced=False),
    Param("model_3parts", "--model-3parts", "三部位模型", "path", None,
          "识别 pedalsole / pedal_margins / epipodium 的 YOLO 权重（threeparts_best.pt）。",
          "模型", dialog_filter="PyTorch 权重 (*.pt *.pth);;所有文件 (*)", advanced=False),
    Param("model_pattern", "--model-pattern", "斑纹模型", "path", None,
          "识别表面斑纹的 YOLO 权重（patterns_best.pt）。", "模型",
          dialog_filter="PyTorch 权重 (*.pt *.pth);;所有文件 (*)", advanced=False),
    Param("input_type", "--input-type", "输入类型", "choice", "auto",
          "auto 自动判断；dir 只按目录读取；file 只按单张图片读取。", "文件匹配",
          choices=("auto", "dir", "file")),
    Param("pattern", "--pattern", "文件名模式", "str", "*-2",
          "不含扩展名的文件名通配符，默认 '*-2'（只处理文件名以 -2 结尾的样本）。", "文件匹配"),
    Param("ext", "--ext", "图片扩展名", "multi", ["jpg", "jpeg", "png"],
          "允许读取的扩展名列表，用空格或逗号分隔。注意大小写敏感（.JPG 不一定被读取）。",
          "文件匹配"),
    Param("conf", "--conf", "三部位置信度", "float", 0.25,
          "YOLO 三部位分割的 conf 阈值，越高越严格。", "推理",
          minimum=0.0, maximum=1.0, step=0.01, decimals=3),
    Param("pattern_conf", "--pattern-conf", "斑纹置信度", "float", 0.20,
          "斑纹分割的 conf 阈值；浅色斑纹较弱时可以适当降低。", "推理",
          minimum=0.0, maximum=1.0, step=0.01, decimals=3),
    Param("iou", "--iou", "NMS IoU 阈值", "float", 0.7,
          "YOLO 重叠框筛选阈值。", "推理", minimum=0.0, maximum=1.0, step=0.05, decimals=2),
    Param("csv_name", "--csv-name", "CSV 文件名", "str", "region_data.csv",
          "汇总表文件名，后续颜色校正会读取该文件。", "输出"),
    Param("csv_append", "--csv-append", "追加写入 CSV", "bool", False,
          "打开后在已有 CSV 末尾追加，不覆盖历史结果。", "输出"),
    Param("patch_size", "--patch-size", "色块边长", "int", 100,
          "代表颜色色块图片的边长（像素）。", "输出", minimum=16, maximum=600, step=10),
    Param("brightness_threshold", "--brightness-threshold", "极暗阈值", "int", 25,
          "统计颜色时过滤亮度低于该值的像素；0 表示不过滤。", "颜色统计",
          minimum=0, maximum=255),
    Param("color_bin_size", "--color-bin-size", "分箱大小", "int", 16,
          "每个通道的颜色分箱宽度，用于把相近颜色归为同一组。", "颜色统计",
          minimum=1, maximum=64),
    Param("pattern_mode", "--pattern-mode", "斑纹模式", "choice", "split",
          "split：同图内分离深色/浅色斑纹（推荐）；deep：只跑深色逻辑；light：只跑浅色逻辑。",
          "斑纹判定", choices=("split", "deep", "light")),
    Param("deep_delta_L", "--deep-delta-L", "深浅亮度差", "float", 8.0,
          "L 通道低于『非斑纹中位亮度 − 阈值』的像素判为深色斑纹。", "斑纹判定",
          minimum=0.0, maximum=40.0, step=0.5, decimals=1),
    Param("deep_color_mode", "--deep-color-mode", "深色取色方式", "choice", "nth_darkest",
          "nth_darkest：按黑度取第 N 名（推荐，避开阴影）；dominant：取主色。", "斑纹判定",
          choices=("nth_darkest", "dominant")),
    Param("deep_color_rank", "--deep-color-rank", "取第几黑", "int", 2,
          "nth_darkest 模式下取第几黑的颜色作为代表色（1=最黑，2=第二黑）。", "斑纹判定",
          minimum=1, maximum=10),
    Param("deep_min_bin_pixels", "--deep-min-bin-pixels", "色组最小像素", "int", 100,
          "颜色组至少包含多少像素才参与『第几黑』排序，用于排除噪点与阴影。"
          "（脚本内置默认 80，本项目验证参数为 100）", "斑纹判定", minimum=0, maximum=5000),
    Param("deep_k", "--deep-k", "深色 kmeans k", "int", 2,
          "深色斑纹聚类的 k 值。", "深色斑纹（高级）", minimum=2, maximum=8),
    Param("deep_texture_ratio", "--deep-texture-ratio", "深色纹理阈值", "float", 1.10,
          "纹理翻转判据：nonpattern 标准差 > pattern 标准差 × 该比值时翻转。", "深色斑纹（高级）",
          minimum=0.5, maximum=3.0, step=0.01, decimals=2),
    Param("deep_flip_min_pixels", "--deep-flip-min-pixels", "深色最小像素", "int", 300,
          "仅当像素数超过该值时才允许纹理翻转。", "深色斑纹（高级）",
          minimum=0, maximum=100000, step=50),
    Param("light_kmeans_k", "--light-kmeans-k", "浅色 kmeans k", "int", 3,
          "浅色斑纹聚类的 k 值。", "浅色斑纹（高级）", minimum=2, maximum=8),
    Param("light_merge_dist", "--light-merge-dist", "浅色合并距离", "float", 12.0,
          "Lab 空间中距离小于该值的聚类中心会被合并。", "浅色斑纹（高级）",
          minimum=0.0, maximum=50.0, step=0.5, decimals=1),
    Param("light_keep_min_component", "--light-keep-min-component", "浅色最小面积", "int", 200,
          "浅色斑纹连通域小于该面积时被剔除。", "浅色斑纹（高级）",
          minimum=0, maximum=100000, step=50),
    Param("light_enable_texture_flip", "--light-enable-texture-flip", "浅色纹理翻转", "bool", False,
          "默认关闭；若发现浅色斑纹经常选反再打开。", "浅色斑纹（高级）"),
    Param("light_texture_ratio", "--light-texture-ratio", "浅色纹理阈值", "float", 1.08,
          "浅色纹理翻转判据阈值。", "浅色斑纹（高级）",
          minimum=0.5, maximum=3.0, step=0.01, decimals=2),
    Param("light_flip_min_pixels", "--light-flip-min-pixels", "浅色最小像素", "int", 500,
          "浅色翻转允许的最小像素数。", "浅色斑纹（高级）",
          minimum=0, maximum=100000, step=50),
    Param("light_seed_agree_thresh", "--light-seed-agree-thresh", "seed 保护阈值", "float", 0.35,
          "seed 重叠比例不低于该值时禁止翻转。", "浅色斑纹（高级）",
          minimum=0.0, maximum=1.0, step=0.05, decimals=2),
)


# ---------------------------------------------------------------------------
# Step 2 颜色校正
# ---------------------------------------------------------------------------

STEP2_PARAMS: tuple[Param, ...] = (
    Param("all", "--all", "第一步结果表", "path", None,
          "第一步生成的 region_data.csv（含各部位 HEX 颜色列）。", "输入输出",
          dialog_filter="表格 (*.csv *.tsv *.txt);;所有文件 (*)", advanced=False),
    Param("real", "--real", "足底实测 Lab", "path", None,
          "足底真实 Lab 数据（real_sorted.txt，需含 SampleID / Pedal_sole_L / a / b）。",
          "输入输出", dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("color_card", "--color-card", "色卡数据", "path", None,
          "色卡拍摄颜色与标准 Lab 对照文件（color_card.txt）。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("out", "--out", "校正结果文件", "save", None,
          "pred_calibrated.tsv 的保存路径；三个诊断文件同步生成在同目录。", "输入输出",
          dialog_filter="TSV (*.tsv);;所有文件 (*)", advanced=False),
    Param("sole_prefix", "--sole-prefix", "足底列前缀", "str", "pedalsole",
          "主表中足底颜色列的前缀，默认 pedalsole。", "列名"),
    Param("margins_prefix", "--margins-prefix", "唇边列前缀", "str", "pedal_margins",
          "主表中唇边颜色列的前缀，默认 pedal_margins。", "列名"),
    Param("margins_L_dL_shrink", "--margins-L-dL-shrink", "唇边 L 强度", "float", 1.0,
          "唇边 L* 样本级校正的缩放系数：1.0 完整校正，0.7 用 70%，0 不校正。",
          "唇边校正", minimum=0.0, maximum=1.0, step=0.05, decimals=2),
)


# ---------------------------------------------------------------------------
# Step 3 表型预测
# ---------------------------------------------------------------------------

STEP3_PARAMS: tuple[Param, ...] = (
    Param("ref_snp", "--ref_snp", "参考群体 SNP", "path", None,
          "训练群体的转置基因型矩阵（第一列样本 ID，其余为 SNP）。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("ref_phe", "--ref_phe", "参考 Lab 表型", "path", None,
          "训练群体真实颜色表型，需含 L、a、b 三列，行顺序与参考 SNP 一致。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("cand_snp", "--cand_snp", "候选群体 SNP", "path", None,
          "待预测群体的转置基因型矩阵，SNP 位点与顺序需与参考群体一致。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("output", "--output", "输出目录", "dir", None,
          "预测结果与模型文件目录；输出文件名由候选 SNP 文件名自动派生。", "输入输出",
          advanced=False),
    Param("n_models", "--n_models", "Bagging 数量", "int", 5,
          "有放回抽样训练的独立模型个数，越多越稳定、耗时越长。", "模型",
          minimum=1, maximum=50),
    Param("epochs", "--epochs", "训练轮数", "int", 100,
          "每个子模型的训练轮数。", "模型", minimum=1, maximum=2000, step=10),
    Param("batch_size", "--batch_size", "批次大小", "int", 64,
          "每次参数更新使用的样本数。", "模型", minimum=1, maximum=1024, step=8),
    Param("models_dir", "--models_dir", "复用模型（可选）", "dir", "",
          "填写含 MTRN_model_*.h5 的目录后，直接使用已有集成模型预测，跳过训练；"
          "留空表示按上面参数重新训练。", "模型", optional=True),
)


# ---------------------------------------------------------------------------
# Step 3 预测准确性评估（corr.py）
# ---------------------------------------------------------------------------

STEP3_EVAL_PARAMS: tuple[Param, ...] = (
    Param("prediction", "--prediction", "预测结果", "path", None,
          "预测得到的 pred_lab.txt（含 ID / L / a / b）。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("true", "--true", "真实表型", "path", None,
          "候选群体真实表型文件（可选，用于计算 r / p / MAE / RMSE）。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("output", "--output", "评估结果目录", "dir", None,
          "评估结果 prediction_evaluation_Lab.txt 的保存目录。", "输入输出", advanced=False),
)


# ---------------------------------------------------------------------------
# Step 4 模型解释（Kernel SHAP）
# ---------------------------------------------------------------------------

STEP4_PARAMS: tuple[Param, ...] = (
    Param("ref_snp", "--ref_snp", "参考群体 SNP", "path", None,
          "用于训练/解释的参考群体基因型矩阵。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("ref_phe", "--ref_phe", "参考 Lab 表型", "path", None,
          "参考群体真实颜色表型（L、a、b）。", "输入输出",
          dialog_filter="文本 (*.txt *.tsv *.csv);;所有文件 (*)", advanced=False),
    Param("output", "--output", "输出目录", "dir", None,
          "SHAP 数组、SNP 重要性表与图件的输出目录。", "输入输出", advanced=False),
    Param("models_dir", "--models_dir", "模型目录", "dir", "",
          "含 MTRN_model_*.h5 的目录；为空时使用输出目录，目录中没有模型则现场训练。",
          "模型", optional=True),
    Param("n_bg", "--n_bg", "背景样本数", "int", 100,
          "Kernel SHAP 的背景样本数，用于近似模型输出基线。", "SHAP",
          minimum=1, maximum=2000, step=10),
    Param("n_explain", "--n_explain", "解释样本数", "int", 0,
          "参与解释的样本数；0 或大于样本总数时解释全部样本。", "SHAP",
          minimum=0, maximum=100000, step=10),
    Param("nsamples", "--nsamples", "SHAP 采样数", "int", 100,
          "每个样本的联盟采样次数；越大越稳定、越慢。", "SHAP", minimum=16, maximum=4096, step=16),
    Param("explain_chunk", "--explain-chunk", "分批样本数", "int", 50,
          "把解释样本分成小批计算，便于进度显示与内存控制；单行结果不受影响。",
          "SHAP", minimum=1, maximum=2000, step=10),
    Param("n_models", "--n_models", "Bagging 数量", "int", 5,
          "当目录中没有 MTRN_model_*.h5 时现场训练的模型数量。", "模型",
          minimum=1, maximum=50),
    Param("epochs", "--epochs", "训练轮数（现场）", "int", 100,
          "仅在没有可加载模型时生效。", "模型", minimum=1, maximum=2000, step=10),
    Param("batch_size", "--batch_size", "批次大小（现场）", "int", 64,
          "仅在没有可加载模型时生效。", "模型", minimum=1, maximum=1024, step=8),
)


# ---------------------------------------------------------------------------
# 绘图参数（plot_interpretation.py）
# ---------------------------------------------------------------------------

SHAP_METRIC_CHOICES = ("abs_SHAP_b", "abs_SHAP_L", "abs_SHAP_a", "abs_SHAP_overall")

PLOT_PARAMS: tuple[Param, ...] = (
    Param("heatmap_rank_by", "--heatmap-rank-by", "热图排序指标", "choice", "abs_SHAP_b",
          "热图挑选 Top SNP 使用的指标。", "热图", choices=SHAP_METRIC_CHOICES),
    Param("heatmap_top_n", "--heatmap-top-n", "热图 SNP 数", "int", 11,
          "热图展示的 SNP 行数。", "热图", minimum=1, maximum=100),
    Param("heatmap_scale", "--heatmap-scale", "热图缩放", "choice", "column",
          "column：每个表型列单独缩放到 0–1（推荐）；global：四列共用范围；none：原始 SHAP。",
          "热图", choices=("column", "global", "none")),
    Param("bar_metric", "--bar-metric", "柱状图指标", "choice", "abs_SHAP_overall",
          "柱状图排序与展示使用的 SHAP 指标。", "柱状图", choices=SHAP_METRIC_CHOICES),
    Param("bar_top_n", "--bar-top-n", "柱状图 SNP 数", "int", 10,
          "柱状图展示的 SNP 数量。", "柱状图", minimum=1, maximum=100),
    Param("bar_normalize", "--bar-normalize", "柱状图归一化", "bool", True,
          "把最大贡献设为 1，其余按比例缩放。", "柱状图"),
    Param("highlight_metric", "--highlight-metric", "高亮 SNP 指标", "choice", "abs_SHAP_b",
          "Manhattan 图红色高亮 SNP 使用的 SHAP 指标。", "Manhattan",
          choices=SHAP_METRIC_CHOICES),
    Param("highlight_top_n", "--highlight-top-n", "高亮数量", "int", 4000,
          "尝试高亮的 Top SNP 数量（只高亮能与 GWAS 坐标匹配的位点）。", "Manhattan",
          minimum=1, maximum=100000, step=100),
    Param("chr_col", "--chr-col", "染色体列名", "str", "chr",
          "GWAS 文件中的染色体列。", "Manhattan"),
    Param("pos_col", "--pos-col", "位置列名", "str", "ps",
          "GWAS 文件中的物理位置列。", "Manhattan"),
    Param("p_col", "--p-col", "P 值列名", "str", "p_wald",
          "GWAS 文件中的 P 值列（默认 p_wald，即 Wald 检验）。", "Manhattan"),
    Param("max_points", "--max-points", "背景散点上限", "int", 300000,
          "Manhattan 图普通位点的最大抽样数量，降低可减少内存与渲染时间。", "Manhattan",
          minimum=1000, maximum=5000000, step=10000),
    Param("chunksize", "--chunksize", "GWAS 分块行数", "int", 250000,
          "读取大型 GWAS 关联文件时的分块行数。", "Manhattan",
          minimum=10000, maximum=2000000, step=10000),
    Param("seed", "--seed", "随机种子", "int", 42,
          "抽样随机种子，固定后图片可重复生成。", "通用", minimum=0, maximum=999999),
    Param("dpi", "--dpi", "图片 DPI", "int", 300,
          "输出图片的分辨率。", "通用", minimum=72, maximum=1200, step=1),
)


STEP_PARAMS: dict[int, tuple[Param, ...]] = {
    1: STEP1_PARAMS,
    2: STEP2_PARAMS,
    3: STEP3_PARAMS,
    4: STEP4_PARAMS,
}


# ---------------------------------------------------------------------------
# 区域定义（界面展示顺序与字段映射）
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Region:
    key: str
    label: str
    label_en: str
    image_suffix: str
    area_col: str
    color_col: str
    pct_col: str | None = None
    lab_prefix: str | None = None
    notes: str = ""
    extra: bool = False


REGIONS: tuple[Region, ...] = (
    Region("pedalsole", "足底", "Pedal Sole", "pedalsole_only",
           "pedalsole_area", "pedalsole_color", lab_prefix="pedalsole"),
    Region("pedal_margins", "唇边", "Pedal Margins", "pedal_margins_only",
           "pedal_margins_area", "pedal_margins_color", lab_prefix="pedal_margins"),
    Region("epipodium", "上足整体", "Epipodium", "epipodium_only",
           "epipodium_area", "epipodium_color", lab_prefix="epipodium"),
    Region("patterns_deep", "上足深色斑纹", "Deep Patterns", "epipodium_pattern_deep_only",
           "patterns_deep_area", "patterns_deep_color", pct_col="patterns_deep_pct",
           lab_prefix="patterns_deep"),
    Region("epipodium_nonpattern", "上足非斑纹", "Non-pattern", "epipodium_nonpattern_only",
           "epipodium_nonpattern_area", "epipodium_nonpattern_color", pct_col="nonpattern_pct",
           lab_prefix="epipodium_nonpattern"),
    Region("patterns_total", "全部斑纹", "All Patterns", "epipodium_pattern_only",
           "patterns_total_area", "patterns_total_color", pct_col="patterns_total_pct",
           lab_prefix="patterns_total", extra=True,
           notes="含深色与浅色斑纹；界面默认折叠展示。"),
    Region("patterns_light", "浅色斑纹", "Light Patterns", "epipodium_pattern_light_only",
           "patterns_light_area", "patterns_light_color", pct_col="patterns_light_pct",
           lab_prefix="patterns_light", extra=True,
           notes="浅色斑纹分割为中间结果，默认折叠展示。"),
)

PRIMARY_REGIONS: tuple[Region, ...] = tuple(r for r in REGIONS if not r.extra)
EXTRA_REGIONS: tuple[Region, ...] = tuple(r for r in REGIONS if r.extra)

#: Step 1 结果页需要展示的中间图（默认不显示，用户可展开）
STEP1_EXTRA_IMAGES: tuple[tuple[str, str], ...] = (
    ("full_mask", "鲍鱼整体掩膜"),
    ("full_keep_inside_white_outside", "整体抠图"),
)


@dataclass(frozen=True)
class RegionFields:
    """颜色校正结果表中某个区域的最终字段名。"""

    region: Region
    keys: dict[str, str] = field(default_factory=dict)

    def lab(self, channel: str) -> str:
        prefix = self.region.lab_prefix or self.region.key
        return f"{prefix}_{channel}_final_model"
