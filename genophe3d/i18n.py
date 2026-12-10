"""界面语言（中文 / English）。

界面文案以中文作为键：``tr("输入与输出")`` 在英文界面下返回 ``"Inputs & outputs"``，
找不到词条时原样返回中文，所以漏翻一处只会显示中文，不会报错。

带变量的文案写成模板，例如 ``tr("已载入 {count} 个样本").format(count=n)``，
中英文模板放在同一张表里，调用方式完全一致。
"""

from __future__ import annotations

#: 支持的语言：代码 → 界面显示名
LANGUAGES: dict[str, str] = {"zh": "中文", "en": "English"}
DEFAULT_LANGUAGE = "zh"

_current = DEFAULT_LANGUAGE


def current_language() -> str:
    """当前界面语言代码。"""
    return _current


def set_language(code: str) -> str:
    """切换界面语言，返回生效后的语言代码。"""
    global _current
    _current = code if code in LANGUAGES else DEFAULT_LANGUAGE
    return _current


def is_english() -> bool:
    """当前是否为英文界面。"""
    return _current == "en"


def language_name(code: str) -> str:
    """语言代码对应的显示名。"""
    return LANGUAGES.get(code, code)


def tr(text: str) -> str:
    """把界面文案翻译成当前语言（缺词条时原样返回）。"""
    if _current == "en":
        return _EN.get(text, text)
    return text


def en(text: str) -> str:
    """取文案的英文版本（中文界面下用作副标题；缺词条时返回空串）。"""
    return _EN.get(text, "")


def tr_join(items) -> str:
    """按当前语言的标点连接若干条目（中文用顿号，英文用逗号）。"""
    separator = ", " if _current == "en" else "、"
    return separator.join(str(item) for item in items)


# ---------------------------------------------------------------------------
# 词条表：中文原文 → 英文
# ---------------------------------------------------------------------------

_EN: dict[str, str] = {
    # ---- 通用 / 组件 ----
    "尚未选择": "Not selected",
    "选择": "Choose",
    "恢复默认": "Reset",
    "清空": "Clear",
    "关闭": "Close",
    "保存": "Save",
    "另存为": "Save as",
    "放大": "Zoom in",
    "缩小": "Zoom out",
    "适应窗口": "Fit to window",
    "复制全部": "Copy all",
    "运行日志": "Run log",
    "当前样本": "Current sample",
    "已用": "Elapsed",
    "预计剩余": "Remaining",
    "准备中…": "Preparing…",
    "等待开始": "Waiting",
    "进行中": "Running",
    "取消任务": "Cancel task",
    "取消": "Cancel",
    "任务运行中{dots}": "Task running{dots}",
    "收起输入": "Collapse inputs",
    "展开输入": "Expand inputs",
    "收起输入区，把空间留给结果；再次点击可展开修改。":
        "Collapse the input area to leave more room for results; click again to expand.",
    "暂无结果": "No results yet",
    "无法读取图片": "Cannot read image",
    "查看图片 — {Path(path).name}": "View image — {Path(path).name}",
    "选择{title}": "Choose {title}",
    "选择{self.label.text()}": "Choose {self.label.text()}",
    "深色斑纹": "Dark pattern",
    "非斑纹": "Non-pattern",
    "{seconds:.0f} 秒": "{seconds:.0f} s",
    "{minutes} 分 {sec:02d} 秒": "{minutes} min {sec:02d} s",
    "{hours} 小时 {minutes:02d} 分": "{hours} h {minutes:02d} min",
    # ---- 主窗口 ----
    "文件": "File",
    "视图": "View",
    "帮助": "Help",
    "语言": "Language",
    "中文": "中文",
    "English": "English",
    "关于 {APP_NAME}": "About {APP_NAME}",
    "设置与环境检测…": "Settings & environment…",
    "设置与环境检测": "Settings & environment",
    "系统设置…": "System Settings…",
    "系统设置": "System Settings",
    "系统设置窗口打开失败：{error}": "Could not open system settings: {error}",
    "文档页面加载失败，请检查程序安装文件是否完整。":
        "The documentation page could not load. Check that the app installation is complete.",
    "文档渲染进程异常退出（状态 {status}，代码 {code}）。":
        "The documentation renderer exited unexpectedly (status {status}, code {code}).",
    "退出 {APP_NAME}": "Quit {APP_NAME}",
    "打开工作目录": "Open workspace folder",
    "显示配置文件": "Show settings file",
    "显示最近的结果目录": "Show latest results folder",
    "使用说明": "Quick start",
    "环境检测…": "Environment check…",
    "就绪": "Ready",
    "任务运行中…": "Task running…",
    "正在执行：{label}": "Running: {label}",
    "无法启动任务：{exc}": "Cannot start task: {exc}",
    "—— 开始执行：{title} ——": "—— Started: {title} ——",
    "环境检测失败：{error}": "Environment check failed: {error}",
    "分析环境就绪 · {suffix}": "Environment ready · {suffix}",
    "内置环境": "built-in environment",
    "缺少依赖：": "Missing dependencies: ",
    "步骤1": "Step 1",
    "步骤2": "Step 2",
    "步骤3": "Step 3",
    "步骤4": "Step 4",
    "步骤1：图像分割": "Step 1 · Image Segmentation",
    "步骤2：颜色校正": "Step 2 · Color Calibration",
    "步骤3：表型预测": "Step 3 · Phenotype Prediction",
    "步骤4：模型解释": "Step 4 · Model Interpretation",
    "绘图": "Plots",
    "还没有可显示的结果目录": "No results folder to show yet",
    "工作目录：{path}": "Workspace: {path}",
    "分析流程：{pipeline} 1.0<br>": "Pipeline: {pipeline} 1.0<br>",
    "运行方式：源码模式 · Python {python}": "Runtime: source mode · Python {python}",
    "运行方式：随程序内置环境（{version}）": "Runtime: built-in environment ({version})",
    "版本 {version}<br><br>": "Version {version}<br><br>",
    "版本 {version}\n\n": "Version {version}\n\n",
    "<b>四步分析流程</b><br>": "<b>Four-step pipeline</b><br>",
    "1. <b>图像分割</b>：选择鲍鱼腹面照片目录与两个 YOLO 权重，输出 region_data.csv 与各区域抠图。<br>":
        "1. <b>Image segmentation</b>: pick the abalone ventral-photo folder and two YOLO weights; "
        "outputs region_data.csv plus per-region crops.<br>",
    "2. <b>颜色校正</b>：用足底实测 Lab 与标准色卡把初始颜色校正成 CIE L*a*b* 表型。<br>":
        "2. <b>Colour calibration</b>: use measured sole Lab values and the colour card to calibrate "
        "initial colours into CIE L*a*b* phenotypes.<br>",
    "3. <b>表型预测</b>：用参考群体训练 Multi-ResNet 集成模型，预测候选群体颜色表型。<br>":
        "3. <b>Phenotype prediction</b>: train the Multi-ResNet ensemble on the reference population "
        "and predict candidate colour phenotypes.<br>",
    "4. <b>模型解释</b>：Kernel SHAP 计算位点贡献，并输出 GWAS Manhattan 图。<br><br>":
        "4. <b>Model interpretation</b>: Kernel SHAP for locus contributions, plus a GWAS Manhattan plot."
        "<br><br>",
    "每一步都可以在「高级参数」里调整脚本参数，默认值已按项目验证结果设置。<br>":
        "Every step exposes its script parameters under “Advanced parameters”; defaults follow the "
        "validated project settings.<br>",
    "运行过程与报错都会显示在「运行日志」面板中，可用 ⌘/Ctrl+L 切换显示。":
        "Progress and errors appear in the “Run log” panel; toggle it with ⌘/Ctrl+L.",
    "所有分析均在独立子进程中运行，界面不会因深度学习框架崩溃而中断。<br><br>":
        "All analyses run in separate subprocesses, so a deep-learning crash never takes the UI down."
        "<br><br>",
    "图像分割与颜色提取 → 颜色校正 → Multi-ResNet 表型预测 → SHAP 与 GWAS 解释。<br>":
        "Image segmentation → colour calibration → Multi-ResNet prediction → SHAP & GWAS "
        "interpretation.<br>",
    "[环境检测] ": "[env] ",
    "\n[环境检测] ": "\n[env] ",
    # ---- 侧栏 ----
    "分析流程": "Workflow",
    "环境检测中…": "Checking environment…",
    "版本 {APP_VERSION}": "Version {APP_VERSION}",
    "颜色表型与基因型预测": "Colour phenotyping and genetics",
    "软件文档": "Documentation",
    "文档首页": "Documentation home",
    "后退": "Back",
    "前进": "Forward",
    "展开侧栏": "Expand sidebar",
    "收起侧栏": "Collapse sidebar",
    "鲍鱼颜色表型分析": "Abalone colour phenotyping",
    # ---- 页面骨架 ----
    "等待运行": "Idle",
    "运行中": "Running",
    "已完成": "Done",
    "失败": "Failed",
    "任务失败": "Task failed",
    "已有任务在运行": "A task is already running",
    "请等待当前任务结束或先取消当前任务。":
        "Wait for the current task to finish, or cancel it first.",
    "正在运行分析…": "Running analysis…",
    "读取数据": "Loading data",
    "训练": "Training",
    "预测": "Prediction",
    "SHAP 计算": "SHAP",
    "阶段：{stage}": "Phase: {stage}",
    "子模型 {model}/{models}": "Sub-model {model}/{models}",
    "第 {epoch}/{epochs} 轮": "Epoch {epoch}/{epochs}",
    "样本 {samples}/{total}": "Samples {samples}/{total}",
    # ---- 路径校验 ----
    "目录存在": "Folder exists",
    "目录不存在": "Folder not found",
    "文件不存在": "File not found",
    "文件为空": "File is empty",
    "不是文件": "Not a file",
    "不是目录": "Not a folder",
    "未找到图片": "No images found",
    "{count} 张图片": "{count} images",
    "扩展名 {suffix} 不常见": "Unusual extension {suffix}",
    "已加载 · {size}": "Loaded · {size}",
    "文本 (*.txt *.tsv *.csv);;所有文件 (*)": "Text (*.txt *.tsv *.csv);;All files (*)",
    "表格 (*.csv *.tsv *.txt);;所有文件 (*)": "Tables (*.csv *.tsv *.txt);;All files (*)",
    "图片 (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)": "Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)",
    "PyTorch 权重 (*.pt *.pth);;所有文件 (*)": "PyTorch weights (*.pt *.pth);;All files (*)",
    "所有文件 (*)": "All files (*)",
    # ---- 高级参数面板 ----
    "高级参数": "Advanced parameters",
    "默认值已按项目验证结果设置，通常无需修改":
        "Defaults follow the validated project settings; usually no change is needed",
    "全部恢复默认": "Reset all to defaults",
    "收起高级参数": "Hide advanced parameters",
    "{title}（点击展开）": "{title} (click to expand)",
    "留空表示使用默认行为": "Leave empty to use the default behaviour",

    # ---- 参数分组 ----
    "输入输出": "Inputs & outputs",
    "模型": "Model",
    "文件匹配": "File matching",
    "推理": "Inference",
    "输出": "Output",
    "颜色统计": "Colour statistics",
    "斑纹判定": "Pattern decision",
    "深色斑纹（高级）": "Dark pattern (advanced)",
    "浅色斑纹（高级）": "Light pattern (advanced)",
    "列名": "Column names",
    "唇边校正": "Margin calibration",
    "SHAP": "SHAP",
    "热图": "Heatmap",
    "柱状图": "Bar chart",
    "Manhattan": "Manhattan",
    "通用": "General",

    # ---- Step 1 参数 ----
    "图像文件夹": "Image folder",
    "待分析的鲍鱼腹面照片目录；程序只读取符合文件名模式与扩展名的图片。":
        "Folder with abalone ventral photos; only files matching the name pattern and extensions "
        "are read.",
    "输出目录": "Output folder",
    "分割图片、颜色色块与 region_data.csv 的保存目录，不存在时自动创建。":
        "Where segmented images, colour patches and region_data.csv are written; created if missing.",
    "三部位模型": "Three-part model",
    "识别 pedalsole / pedal_margins / epipodium 的 YOLO 权重（threeparts_best.pt）。":
        "YOLO weights detecting pedalsole / pedal_margins / epipodium (threeparts_best.pt).",
    "斑纹模型": "Pattern model",
    "识别表面斑纹的 YOLO 权重（patterns_best.pt）。":
        "YOLO weights detecting surface patterns (patterns_best.pt).",
    "输入类型": "Input type",
    "auto 自动判断；dir 只按目录读取；file 只按单张图片读取。":
        "auto detects automatically; dir reads a folder; file reads a single image.",
    "文件名模式": "Filename pattern",
    "不含扩展名的文件名通配符，默认 '*-2'（只处理文件名以 -2 结尾的样本）。":
        "Filename wildcard without extension; default '*-2' (names ending with -2).",
    "图片扩展名": "Image extensions",
    "允许读取的扩展名列表，用空格或逗号分隔。注意大小写敏感（.JPG 不一定被读取）。":
        "Extensions to read, separated by spaces or commas (case-sensitive).",
    "递归子目录": "Scan subfolders",
    "打开后会递归读取输入目录下的所有子文件夹。":
        "When enabled, all subfolders of the input folder are scanned too.",
    "三部位置信度": "Three-part confidence",
    "YOLO 三部位分割的 conf 阈值，越高越严格。":
        "conf threshold of the three-part model; higher is stricter.",
    "斑纹置信度": "Pattern confidence",
    "斑纹分割的 conf 阈值；浅色斑纹较弱时可以适当降低。":
        "conf threshold of the pattern model; lower it when light patterns are weak.",
    "NMS IoU 阈值": "NMS IoU threshold",
    "YOLO 重叠框筛选阈值。": "Overlap suppression threshold for YOLO boxes.",
    "推理设备": "Device",
    "留空表示自动选择；可填 cpu 或 GPU 序号（如 0）。":
        "Empty means automatic; use cpu or a GPU index such as 0.",
    "CSV 文件名": "CSV file name",
    "汇总表文件名，后续颜色校正会读取该文件。":
        "Name of the summary table; colour calibration reads this file.",
    "追加写入 CSV": "Append to CSV",
    "打开后在已有 CSV 末尾追加，不覆盖历史结果。":
        "Append to an existing CSV instead of overwriting earlier results.",
    "色块边长": "Colour patch size",
    "代表颜色色块图片的边长（像素）。":
        "Side length in pixels of the representative colour patch.",
    "极暗阈值": "Dark-pixel threshold",
    "统计颜色时过滤亮度低于该值的像素；0 表示不过滤。":
        "Ignore pixels darker than this when averaging colours; 0 disables the filter.",
    "分箱大小": "Colour bin size",
    "每个通道的颜色分箱宽度，用于把相近颜色归为同一组。":
        "Bin width per channel, grouping similar colours together.",
    "斑纹模式": "Pattern mode",
    "split：同图内分离深色/浅色斑纹（推荐）；deep：只跑深色逻辑；light：只跑浅色逻辑。":
        "split separates dark and light patterns in one image (recommended); deep runs dark only; "
        "light runs light only.",
    "深浅亮度差": "Dark/light L* gap",
    "L 通道低于『非斑纹中位亮度 − 阈值』的像素判为深色斑纹。":
        "Pixels with L* below the median L* of non-pattern minus this threshold count as dark pattern.",
    "深色取色方式": "Dark pattern colour mode",
    "nth_darkest：按黑度取第 N 名（推荐，避开阴影）；dominant：取主色。":
        "nth_darkest picks the Nth darkest colour (recommended, avoids shadows); dominant uses the "
        "dominant colour.",
    "取第几黑": "Darkest rank",
    "nth_darkest 模式下取第几黑的颜色作为代表色（1=最黑，2=第二黑）。":
        "Which darkest colour to use in nth_darkest mode (1 = darkest, 2 = second darkest).",
    "色组最小像素": "Min pixels per bin",
    "颜色组至少包含多少像素才参与『第几黑』排序，用于排除噪点与阴影。（脚本内置默认 80，本项目验证参数为 100）":
        "Colour bins need at least this many pixels to join the darkest ranking, filtering noise and "
        "shadows (script default 80; validated value 100).",
    "深色 kmeans k": "Dark k-means k",
    "深色斑纹聚类的 k 值。": "k value for dark-pattern clustering.",
    "深色纹理阈值": "Dark texture-flip ratio",
    "纹理翻转判据：nonpattern 标准差 > pattern 标准差 × 该比值时翻转。":
        "Flip when the non-pattern standard deviation exceeds the pattern one by this ratio.",
    "深色最小像素": "Dark flip min pixels",
    "仅当像素数超过该值时才允许纹理翻转。":
        "Texture flipping is allowed only above this pixel count.",
    "浅色 kmeans k": "Light k-means k",
    "浅色斑纹聚类的 k 值。": "k value for light-pattern clustering.",
    "浅色合并距离": "Cluster merge distance",
    "Lab 空间中距离小于该值的聚类中心会被合并。":
        "Cluster centres closer than this in Lab space are merged.",
    "浅色最小面积": "Light min component area",
    "浅色斑纹连通域小于该面积时被剔除。":
        "Light-pattern components smaller than this are dropped.",
    "浅色纹理翻转": "Enable light flip",
    "默认关闭；若发现浅色斑纹经常选反再打开。":
        "Off by default; enable it if light patterns are often picked the wrong way round.",
    "浅色纹理阈值": "Light texture-flip ratio",
    "浅色纹理翻转判据阈值。": "Ratio used by the light texture-flip rule.",
    "浅色最小像素": "Light flip min pixels",
    "浅色翻转允许的最小像素数。": "Minimum pixel count for light flipping.",
    "seed 保护阈值": "Light seed agreement",
    "seed 重叠比例不低于该值时禁止翻转。":
        "Flipping is forbidden when the seed overlap reaches this value.",

    # ---- Step 2 参数 ----
    "第一步结果表": "Step 1 result table",
    "第一步生成的 region_data.csv（含各部位 HEX 颜色列）。":
        "region_data.csv from step 1 (with per-region HEX colour columns).",
    "足底实测 Lab": "Measured sole Lab",
    "足底真实 Lab 数据（real_sorted.txt，需含 SampleID / Pedal_sole_L / a / b）。":
        "Measured sole Lab data (real_sorted.txt with SampleID / Pedal_sole_L / a / b).",
    "色卡数据": "Colour card data",
    "色卡拍摄颜色与标准 Lab 对照文件（color_card.txt）。":
        "Captured colour-card colours versus reference Lab (color_card.txt).",
    "校正结果文件": "Calibration output file",
    "pred_calibrated.tsv 的保存路径；三个诊断文件同步生成在同目录。":
        "Where pred_calibrated.tsv is saved; three diagnostic files go to the same folder.",
    "足底列前缀": "Sole column prefix",
    "主表中足底颜色列的前缀，默认 pedalsole。":
        "Prefix of the sole colour columns in the main table; default pedalsole.",
    "唇边列前缀": "Margin column prefix",
    "主表中唇边颜色列的前缀，默认 pedal_margins。":
        "Prefix of the margin colour columns; default pedal_margins.",
    "唇边 L 强度": "Margin L* strength",
    "唇边 L* 样本级校正的缩放系数：1.0 完整校正，0.7 用 70%，0 不校正。":
        "Scale for per-sample margin L* calibration: 1.0 full, 0.7 uses 70%, 0 disables it.",

    # ---- Step 3 / 4 参数 ----
    "参考群体 SNP": "Reference SNPs",
    "训练群体的转置基因型矩阵（第一列样本 ID，其余为 SNP）。":
        "Transposed genotype matrix of the training set (first column = sample ID).",
    "参考 Lab 表型": "Reference Lab phenotype",
    "训练群体真实颜色表型，需含 L、a、b 三列，行顺序与参考 SNP 一致。":
        "Measured colour phenotypes with L, a, b columns, in the same row order as the reference SNPs.",
    "候选群体 SNP": "Candidate SNPs",
    "待预测群体的转置基因型矩阵，SNP 位点与顺序需与参考群体一致。":
        "Transposed genotype matrix to predict; SNP set and order must match the reference.",
    "预测结果与模型文件目录；输出文件名由候选 SNP 文件名自动派生。":
        "Folder for predictions and models; the output name is derived from the candidate SNP file.",
    "Bagging 数量": "Bagging models",
    "有放回抽样训练的独立模型个数，越多越稳定、耗时越长。":
        "Number of bootstrapped models; more is more stable and slower.",
    "训练轮数": "Epochs",
    "每个子模型的训练轮数。": "Training epochs per sub-model.",
    "批次大小": "Batch size",
    "每次参数更新使用的样本数。": "Samples per parameter update.",
    "复用模型（可选）": "Reuse models (optional)",
    "填写含 MTRN_model_*.h5 的目录后，直接使用已有集成模型预测，跳过训练；留空表示按上面参数重新训练。":
        "Point to a folder with MTRN_model_*.h5 to predict with the existing ensemble and skip "
        "training; empty retrains with the settings above.",
    "预测结果": "Predictions",
    "预测得到的 pred_lab.txt（含 ID / L / a / b）。": "Predicted pred_lab.txt (ID / L / a / b).",
    "真实表型": "Observed phenotypes",
    "候选群体真实表型文件（可选，用于计算 r / p / MAE / RMSE）。":
        "Observed phenotypes of the candidate set (optional; used for r / p / MAE / RMSE).",
    "评估结果目录": "Evaluation output folder",
    "评估结果 prediction_evaluation_Lab.txt 的保存目录。":
        "Folder for prediction_evaluation_Lab.txt.",
    "用于训练/解释的参考群体基因型矩阵。":
        "Reference genotype matrix used for training and explanation.",
    "参考群体真实颜色表型（L、a、b）。": "Measured reference phenotypes (L, a, b).",
    "GWAS 结果（可选）": "GWAS results (optional)",
    "SHAP 重要性表": "SHAP importance table",
    "使用已有模型": "Using existing models",
    "SHAP 数组、SNP 重要性表与图件的输出目录。":
        "Folder for SHAP arrays, SNP importance tables and figures.",
    "模型目录": "Model folder",
    "含 MTRN_model_*.h5 的目录；为空时使用输出目录，目录中没有模型则现场训练。":
        "Folder with MTRN_model_*.h5; empty uses the output folder, and models are trained on the fly "
        "if none are found.",
    "背景样本数": "Background samples",
    "Kernel SHAP 的背景样本数，用于近似模型输出基线。":
        "Number of background samples used to approximate the model baseline.",
    "解释样本数": "Explained samples",
    "参与解释的样本数；0 或大于样本总数时解释全部样本。":
        "Samples to explain; 0 or a value above the total explains every sample.",
    "SHAP 采样数": "Kernel SHAP samples",
    "每个样本的联盟采样次数；越大越稳定、越慢。":
        "Coalition samples per instance; larger is more stable and slower.",
    "分批样本数": "Explain chunk size",
    "把解释样本分成小批计算，便于进度显示与内存控制；单行结果不受影响。":
        "Split explained samples into batches for progress and memory control; results are unchanged.",
    "当目录中没有 MTRN_model_*.h5 时现场训练的模型数量。":
        "Number of models trained on the fly when no MTRN_model_*.h5 is found.",
    "训练轮数（现场）": "Epochs (if training)",
    "批次大小（现场）": "Batch size (if training)",
    "仅在没有可加载模型时生效。": "Only used when no model can be loaded.",

    # ---- 绘图参数 ----
    "热图排序指标": "Heatmap ranking metric",
    "热图挑选 Top SNP 使用的指标。": "Metric used to pick the top SNPs for the heatmap.",
    "热图 SNP 数": "Heatmap SNP count",
    "热图展示的 SNP 行数。": "Number of SNP rows drawn in the heatmap.",
    "热图缩放": "Heatmap scaling",
    "column：每个表型列单独缩放到 0–1（推荐）；global：四列共用范围；none：原始 SHAP。":
        "column scales each phenotype column to 0–1 (recommended); global shares one range; none "
        "uses raw SHAP.",
    "柱状图指标": "Bar chart metric",
    "柱状图排序与展示使用的 SHAP 指标。": "SHAP metric used to sort and draw the bar chart.",
    "柱状图 SNP 数": "Bar chart SNP count",
    "柱状图展示的 SNP 数量。": "Number of SNPs shown in the bar chart.",
    "柱状图归一化": "Normalise bars",
    "把最大贡献设为 1，其余按比例缩放。":
        "Scale the largest contribution to 1 and the rest proportionally.",
    "高亮 SNP 指标": "Highlight metric",
    "Manhattan 图红色高亮 SNP 使用的 SHAP 指标。":
        "SHAP metric used for the highlighted SNPs in the Manhattan plot.",
    "高亮数量": "Highlight count",
    "尝试高亮的 Top SNP 数量（只高亮能与 GWAS 坐标匹配的位点）。":
        "How many top SNPs to try highlighting (only those matching GWAS coordinates).",
    "染色体列名": "Chromosome column",
    "GWAS 文件中的染色体列。": "Chromosome column in the GWAS file.",
    "位置列名": "Position column",
    "GWAS 文件中的物理位置列。": "Physical position column in the GWAS file.",
    "P 值列名": "P-value column",
    "GWAS 文件中的 P 值列（默认 p_wald，即 Wald 检验）。":
        "P-value column in the GWAS file (default p_wald, the Wald test).",
    "背景散点上限": "Background points cap",
    "Manhattan 图普通位点的最大抽样数量，降低可减少内存与渲染时间。":
        "Maximum sampled background points; lowering it saves memory and rendering time.",
    "GWAS 分块行数": "GWAS chunk size",
    "读取大型 GWAS 关联文件时的分块行数。": "Rows per chunk when reading large GWAS files.",
    "随机种子": "Random seed",
    "抽样随机种子，固定后图片可重复生成。":
        "Seed for sampling; fixing it keeps figures reproducible.",
    "图片 DPI": "Figure DPI",
    "输出图片的分辨率。": "Resolution of the exported figures.",

    # ---- Step 1 页面 ----
    "输入与输出": "Inputs & outputs",
    "选择图片目录、结果目录与两个 YOLO 分割模型":
        "Pick the image folder, output folder and the two YOLO models",
    "选择包含鲍鱼照片的文件夹": "Folder with abalone photos",
    "选择保存分割结果的目录": "Folder for segmentation results",
    "程序只读取文件名符合模式且扩展名匹配的图片":
        "Only files matching the name pattern and extensions are read",
    "识别足底 / 唇边 / 上足": "Detects sole / margins / epipodium",
    "识别上足表面斑纹": "Detects epipodium surface patterns",
    "开始分割": "Start segmentation",
    "载入已有结果": "Load existing results",
    "打开输出目录": "Open output folder",
    "尚未运行分割": "Segmentation has not run yet",
    "请先确认：": "Please check: ",
    "图像文件夹不存在": "image folder does not exist",
    "模型文件不存在": "model file does not exist",
    "请先选择图像文件夹、结果输出目录以及两个分割模型。":
        "Select the image folder, output folder and both segmentation models first.",
    "缺少必要输入": "Missing required input",
    "高级参数（分割与颜色统计）": "Advanced parameters (segmentation & colour stats)",
    "样本分割结果": "Segmentation results",
    "按“原始图片 → 区域分割 → 代表颜色”顺序展示":
        "Shown as “original image → region mask → representative colour”",
    "查看 CSV": "View CSV",
    "足底面积": "Sole area",
    "唇边面积": "Margin area",
    "上足面积": "Epipodium area",
    "深色面积": "Dark pattern area",
    "非斑纹面积": "Non-pattern area",
    "原始图片": "Original image",
    "代表颜色": "Representative colour",
    "区域": "Region",
    "面积（像素）": "Area (px)",
    "占上足比例": "Share of epipodium",
    "占上足 {pct:.2f}%": "{pct:.2f}% of epipodium",
    "其它中间结果（整体掩膜 / 全部斑纹 / 浅色斑纹）":
        "Other intermediate results (full mask / all patterns / light patterns)",
    "导出 region_data.csv": "Export CSV",
    "下一步：颜色校正": "Next: calibration",
    "已载入 {count} 个样本的结果 · {path}": "Loaded results for {count} samples · {path}",
    "共 {count} 个样本 · {name}": "{count} samples · {name}",
    "{count} 个样本 · {name} · ": "{count} samples · {name} · ",
    "尚未在输出目录中找到 region_data.csv，请先运行分割。":
        "region_data.csv was not found in the output folder; run segmentation first.",
    "当前输出目录中还没有 region_data.csv。": "No region_data.csv in the output folder yet.",
    "读取 region_data.csv 失败：{exc}": "Failed to read region_data.csv: {exc}",
    "结果已载入": "Results loaded",
    "分割完成，结果保存在 {path}": "Segmentation finished; results saved to {path}",
    "分割失败：{message}": "Segmentation failed: {message}",
    "正在分割图片…": "Segmenting images…",
    "正在加载模型并分割图片…": "Loading models and segmenting images…",
    "已处理 {processed}/{total} 张图片": "Processed {processed}/{total} images",
    "（{failed} 张失败）": " ({failed} failed)",
    "导出完成": "Export finished",
    "已导出到：{target}": "Exported to: {target}",
    "尚未生成": "Nothing generated yet",
    "请先运行图像分割。": "Run image segmentation first.",

    # ---- Step 2 页面 ----
    "校正第一步得到的初始颜色，输出最终 CIE L*a*b* 表型":
        "Calibrate the initial colours from step 1 into final CIE L*a*b* phenotypes",
    "第一步生成的区域颜色与面积表": "Region colour and area table produced by step 1",
    "足底真实 L*a*b*，用于建立拍摄颜色与真实颜色的关系":
        "Measured sole L*a*b* used to relate captured colours to true colours",
    "色卡在照片中的颜色与标准 Lab 对照":
        "Colour-card colours in the photo versus reference Lab values",
    "最终 L*a*b* 表型文件；同目录会生成三个诊断文件":
        "Final L*a*b* phenotype file; three diagnostic files are written next to it",
    "校正模式": "Calibration mode",
    "自定义校正（使用所选文件）": "Custom calibration (use selected files)",
    "默认校正（使用软件内置基准数据）": "Default calibration (use built-in reference data)",
    "开始颜色校正": "Start colour calibration",
    "打开结果目录": "Open results folder",
    "尚未运行颜色校正": "Colour calibration has not run yet",
    "文件不存在：": "Missing files: ",
    "高级参数（列名与唇边校正强度）": "Advanced parameters (columns & margin strength)",
    "校正结果": "Calibration results",
    "每个区域的最终 CIE L*a*b* 颜色表型（保留两位小数）":
        "Final CIE L*a*b* phenotype per region (two decimals)",
    "校正样本数": "Calibrated samples",
    "实测锚定": "Anchored by measured sole",
    "色卡色块": "Colour-card patches",
    "显示全部区域（含全部斑纹 / 浅色斑纹）":
        "Show all regions (including all / light patterns)",
    "组织区域": "Tissue region",
    "分割结果": "Segmentation",
    "校正前代表颜色": "Colour before calibration",
    "最终 CIE L*a*b*": "Final CIE L*a*b*",
    "足底有实测 Lab 锚定": "Anchored by measured sole Lab",
    "无个体实测锚定（使用训练样本平均偏移量）":
        "No per-sample anchor (using the mean offset of training samples)",
    "无实测锚定的样本使用平均偏移量":
        "Samples without a measured anchor use the mean offset",
    "说明：最终颜色使用 *_final_model 字段；校正前颜色为第一步提取的拍摄颜色，":
        "Note: final colours come from the *_final_model fields; “before” colours are the captured "
        "colours from step 1 — ",
    "两者对比可直观看出光照与相机偏差被修正的程度。":
        "comparing them shows how much lighting and camera bias were corrected.",
    "上一步：图像分割": "Back: segmentation",
    "下一步：表型预测": "Next: prediction",
    "查看诊断文件": "Diagnostics",
    "导出 pred_calibrated.tsv": "Export TSV",
    "尚未找到 pred_calibrated.tsv，请先运行颜色校正。":
        "pred_calibrated.tsv was not found; run colour calibration first.",
    "请先运行颜色校正。": "Run colour calibration first.",
    "请先选择校色结果文件的保存位置。": "Choose where to save the calibration result file.",
    "缺少输出路径": "Missing output path",
    "校正完成：{samples} 个样本": "Calibration finished: {samples} samples",
    "将写入该文件": "Will be written",
    "已载入 {count} 个样本的校正结果 · {path}":
        "Loaded calibration results for {count} samples · {path}",
    "读取校正结果失败：{exc}": "Failed to read calibration results: {exc}",
    "颜色校正失败：{message}": "Colour calibration failed: {message}",
    "正在拟合颜色校正模型…": "Fitting the colour-calibration model…",
    "正在进行颜色校正…": "Running colour calibration…",
    "诊断文件": "Diagnostic files",
    "没有诊断文件": "No diagnostic files",
    "当前结果目录中没有找到诊断文件。": "No diagnostic files were found in the results folder.",
    "已在系统中打开：{name}": "Opened in the system viewer: {name}",
    "个样本": " samples",
    "（{count} 个有足底实测锚定）": " ({count} anchored by measured sole)",
    "色卡对照数量": "Colour-card pairs",
    "{name}：{rows} 行 × {cols} 列": "{name}: {rows} rows × {cols} columns",
    "{name}：读取失败（{exc}）": "{name}: failed to read ({exc})",

    # ---- Step 3 页面 ----
    "参考群体用于训练集成模型，候选群体用于预测颜色表型":
        "The reference population trains the ensemble; candidates are predicted",
    "第一列为样本 ID，其余列为 SNP 基因型":
        "First column is the sample ID, the rest are SNP genotypes",
    "需包含 L、a、b 三列，行顺序与参考 SNP 一致":
        "Needs L, a, b columns in the same row order as the reference SNPs",
    "SNP 数量与顺序需与参考群体完全一致":
        "SNP set and order must match the reference population exactly",
    "test_lab_phe.txt（提供后自动评估准确率）":
        "test_lab_phe.txt (accuracy is evaluated automatically when provided)",
    "留空表示按参数重新训练": "Empty means retrain with the parameters",
    "指向含 MTRN_model_*.h5 的目录可跳过训练，直接预测":
        "Point to a folder with MTRN_model_*.h5 to skip training and predict directly",
    "开始预测": "Start prediction",
    "仅重新评估": "Re-evaluate only",
    "尚未运行表型预测": "Phenotype prediction has not run yet",
    "高级参数（模型与训练设置）": "Advanced parameters (model & training)",
    "预测值与观测值对比、以及整体预测准确性":
        "Predicted versus observed values and overall accuracy",
    "候选样本": "Candidate samples",
    "SNP 位点数": "SNP loci",
    "集成模型": "Ensemble models",
    "匹配样本": "Matched samples",
    "预测 Lab 结果": "Predicted Lab",
    "预测 vs 观测": "Predicted vs observed",
    "预测准确性（corr.py 输出）": "Accuracy (corr.py output)",
    "性状": "Trait",
    "预测值": "Predicted",
    "观测值": "Observed",
    "误差": "Error",
    "r 越接近 1 表示预测趋势越一致；MAE / RMSE 越小越好。":
        "r close to 1 means the trends agree; smaller MAE / RMSE is better.",
    "评估只使用预测文件与观测文件中都存在的样本。":
        "Only samples present in both files are evaluated.",
    "尚无评估结果。选择观测表型后点击『仅重新评估』（或直接开始预测）即可生成 ":
        "No evaluation yet. Select observed phenotypes and click “Re-evaluate only” (or just start "
        "prediction) to generate ",
    "上一步：颜色校正": "Back: calibration",
    "下一步：模型解释": "Next: interpretation",
    "导出对比结果": "Export comparison",
    "导出预测结果": "Export predictions",
    "尚未找到预测结果文件，请先运行表型预测。":
        "No prediction file found; run phenotype prediction first.",
    "请先运行表型预测。": "Run phenotype prediction first.",
    "请选择结果输出目录。": "Choose the results output folder.",
    "缺少输出目录": "Missing output folder",
    "缺少观测表型": "Missing observed phenotypes",
    "缺少预测结果": "Missing predictions",
    "请先选择观测表型文件（可选输入）。": "Select the observed phenotype file first (optional input).",
    "未选择观测表型文件，无法生成对比结果。":
        "No observed phenotype file selected, so no comparison can be generated.",
    "未找到预测文件：{path}": "Prediction file not found: {path}",
    "未提供观测表型，仅显示预测值": "No observed phenotypes; showing predictions only",
    "观测表型（可选）": "Observed (optional)",
    "观测表型已载入：{count} 个样本": "Observed phenotypes loaded: {count} samples",
    "观测表型读取失败：{exc}": "Failed to read observed phenotypes: {exc}",
    "预测完成：{samples} 个候选样本": "Prediction finished: {samples} candidate samples",
    "（复用已训练模型）": " (reused trained models)",
    "评估完成：{matched} 个样本匹配 · 已生成 prediction_evaluation_Lab.txt":
        "Evaluation finished: {matched} samples matched · prediction_evaluation_Lab.txt written",
    "评估结果已载入 · {name}": "Evaluation loaded · {name}",
    "与参考群体一致的位点数": "Loci matching the reference population",
    "按参数训练": "Trained with parameters",
    "复用已有模型": "Reused existing models",
    "目录中没有 MTRN_model_*.h5": "No MTRN_model_*.h5 in this folder",
    "已载入 {count} 个预测结果 · {path}": "Loaded {count} predictions · {path}",
    "{count} 个样本 · {name}": "{count} samples · {name}",
    "读取预测结果失败：{exc}": "Failed to read predictions: {exc}",
    "表型预测失败：{message}": "Phenotype prediction failed: {message}",
    "正在训练集成模型并预测…": "Training the ensemble and predicting…",
    "正在训练 Multi-ResNet 集成模型…": "Training the Multi-ResNet ensemble…",
    "正在评估预测准确性…": "Evaluating prediction accuracy…",
    "正在计算 r / MAE / RMSE…": "Computing r / MAE / RMSE…",
    "{sample} — 预测 Lab 结果": "{sample} — predicted Lab",
    "{sample} — 预测 vs 观测": "{sample} — predicted vs observed",
    "请确认{label}存在：{value}": "{label} does not exist: {value}",

    # ---- Step 4 页面 ----
    "复用训练好的集成模型计算 SHAP 贡献，并生成热图、柱状图与 Manhattan 图":
        "Reuse the trained ensemble to compute SHAP contributions and draw the heatmap, bar chart "
        "and Manhattan plot",
    "与训练模型时使用的基因型文件必须完全一致":
        "Must match the genotype file used for training exactly",
    "该文件决定解释哪一个颜色表型（区域）":
        "This file decides which colour phenotype (region) is explained",
    "留空使用结果输出目录": "Empty uses the results output folder",
    "包含 MTRN_model_*.h5 的目录；没有模型时会现场训练":
        "Folder containing MTRN_model_*.h5; models are trained on the fly when missing",
    "提供后才会绘制 Manhattan 图，并用红色高亮 SHAP 重要位点":
        "Only then is the Manhattan plot drawn, highlighting important SHAP loci in red",
    "用于绘图的 SNP 重要性表；按下方性状自动定位":
        "SNP importance table used for plotting; located automatically from the trait below",
    "表型区域": "Phenotype region",
    "性状 / 指标": "Trait / metric",
    "运行模式": "Run mode",
    "使用已有 SHAP 结果（快速 · 仅绘图）": "Use existing SHAP results (fast · plotting only)",
    "重新计算 SHAP（基于集成模型 · 耗时）": "Recompute SHAP (ensemble based · slow)",
    "运行解释": "Run interpretation",
    "尚未运行模型解释": "Model interpretation has not run yet",
    "高级参数（SHAP 计算）": "Advanced parameters (SHAP)",
    "高级参数（图件绘制）": "Advanced parameters (figures)",
    "模型解释结果": "Interpretation results",
    "SHAP 贡献热图、Top SNP 柱状图与 GWAS Manhattan 图":
        "SHAP heatmap, top-SNP bar chart and GWAS Manhattan plot",
    "位点数": "Loci in the importance table",
    "已生成图件": "Figures generated",
    "SHAP 贡献热图": "SHAP contribution heatmap",
    "Top SNP 柱状图": "Top SNP bar chart",
    "GWAS Manhattan 图": "GWAS Manhattan plot",
    "热图 / 柱状图 / Manhattan": "Heatmap / bar / Manhattan",
    "SNP 重要性排序（Top 30）": "SNP importance ranking (top 30)",
    "上一步：表型预测": "Back: prediction",
    "导出图件": "Export figures",
    "完成分析": "Finish",
    "分析完成": "Analysis complete",
    "GenoPhe3D 四步分析已全部完成。\n": "All four GenoPhe3D steps are complete.\n",
    "上次运行的设置": "Settings from the last run",
    "结果目录：": "Results folder: ",
    "已导出：": "Exported: ",
    "选择导出目录": "Choose export folder",
    "当前还没有可导出的图件。": "There are no figures to export yet.",
    "尚未找到 SHAP 重要性表；可切换到『重新计算 SHAP』或指定已有表格。":
        "No SHAP importance table found; switch to “Recompute SHAP” or point to an existing table.",
    "请先切换到『重新计算 SHAP』模式，或在高级参数中指定已有表格。":
        "Switch to “Recompute SHAP” mode first, or point to an existing table in the advanced "
        "parameters.",
    "缺少 SHAP 结果": "Missing SHAP results",
    "请确认{label}存在。": "{label} does not exist.",
    "模型解释失败": "Model interpretation failed",
    "模型解释失败：{message}": "Model interpretation failed: {message}",
    "正在计算 SHAP 贡献并绘图…": "Computing SHAP contributions and drawing figures…",
    "准备模型解释…": "Preparing model interpretation…",
    "SHAP 计算完成": "SHAP finished",
    "SHAP 计算完成：解释 {explained} 个样本": "SHAP finished: {explained} samples explained",
    "图件生成完成：{count} 个输出文件": "Figures generated: {count} output files",
    "已载入 SNP 重要性表 · {name}": "SNP importance table loaded · {name}",
    "{count} 个位点 · {name}": "{count} loci · {name}",
    "读取 SHAP 表失败：{exc}": "Failed to read the SHAP table: {exc}",
    "找到 {count} 个模型": "Found {count} models",
    "全部样本": "All samples",
    "未找到 {wanted}。\n": "Not found: {wanted}.\n",
    "未设置": "not set",
    "足底": "Sole",
    "唇边": "Margin",
    "上足整体": "Epipodium",
    "上足深色斑纹": "Epipodium dark pattern",
    "上足非斑纹": "Epipodium non-pattern",
    "L*（明度）": "L* (lightness)",
    "a*（红—绿）": "a* (red–green)",
    "b*（黄—蓝）": "b* (yellow–blue)",
    "Overall（综合）": "Overall",

    # ---- 设置与环境检测 ----
    "运行环境": "Runtime environment",
    "分析脚本使用下面的 Python 解释器运行（应与界面一致）":
        "Analysis scripts run with the Python interpreter below (match it with the UI)",
    "Python 解释器": "Python interpreter",
    "需要安装 numpy / pandas / torch / ultralytics / tensorflow / shap":
        "Requires numpy / pandas / torch / ultralytics / tensorflow / shap",
    "随程序内置（无需配置）": "Bundled with the app (nothing to configure)",
    "打包版本已内置完整分析环境；源码运行时才会使用外部解释器。":
        "The packaged app ships the full environment; an external interpreter is only used when "
        "running from source.",
    "重新检测": "Re-check",
    "复制环境信息": "Copy environment info",
    "环境信息已复制到剪贴板": "Environment info copied to the clipboard",
    "正在检测环境…": "Checking the environment…",
    "分析环境就绪 · 内置环境": "Environment ready · built-in",
    "分析环境就绪 · Python {version}": "Environment ready · Python {version}",
    "部分依赖缺失": "Some dependencies are missing",
    "缺失依赖": "Missing dependencies",
    "{ok}/{total} 个环节依赖完整": "{ok}/{total} steps have all dependencies",
    "需要的依赖": "Required packages",
    "步骤": "Step",
    "状态": "Status",
    "版本": "Version",
    "缺失": "missing",
    "已安装": "installed",
    "{label}：{status}": "{label}: {status}",
    "项目路径": "Project paths",
    "软件按项目结构自动定位模型、测试数据与结果目录":
        "The app locates models, sample data and results from the project structure",
    "项目根目录": "Project root",
    "配置文件": "Settings file",
    "在文件夹中显示": "Show in folder",
    "重置全部高级参数": "Reset all advanced parameters",
    "高级参数已重置为默认值（重新打开软件后生效）":
        "Advanced parameters were reset to defaults (effective after restarting the app)",
    "关于": "About",
    "{app} 桌面分析平台\n": "{app} desktop analysis platform\n",
    "分析流程：图像分割与颜色提取 → 颜色校正 → Multi-ResNet 表型预测 → SHAP 与 GWAS 解释。\n":
        "Pipeline: image segmentation → colour calibration → Multi-ResNet prediction → SHAP & GWAS "
        "interpretation.\n",
    "所有分析均在独立子进程中运行，界面不会因为深度学习框架崩溃而中断。":
        "Every analysis runs in a separate subprocess, so the UI survives deep-learning crashes.",
    "图件绘制": "Figure plotting",

    # ---- 语言菜单 ----
    "界面语言": "Interface language",
    "环境信息": "environment info",
    "解释器": "Interpreter",
    "缺少 ": "missing ",
    # ---- 界面与语言 ----
    "界面与语言": "Interface & language",
    "切换后界面会立即按所选语言重建，并把选择记住":
        "The interface is rebuilt in the selected language right away, and the choice is remembered",
    "示例数据（Demo）": "Demo data",
    "启动时载入示例数据": "Load demo data at startup",
    "开启后四个步骤启动即填入示例数据；手动选择自己的文件会自动退出示例模式。":
        "With this on, all four steps start with demo data; picking your own files leaves demo mode "
        "automatically.",
    "数据目录": "Data folder",
    "安装目录": "Install folder",
    "资源目录": "Resource folder",
    "固定资产": "fixed assets",
    "软件自带 · {size}": "Bundled · {size}",
    "示例数据已填入四个步骤": "Demo data filled in for all four steps",
    "已关闭示例模式：启动时不再自动填示例数据":
        "Demo mode is off: startup no longer fills demo data",
    # ---- 项目 ----
    "新建分析项目": "New analysis project",
    "创建分析项目": "Create an analysis project",
    "四步分析的所有结果都会保存到项目文件夹里，创建后即可开始分析。":
        "All four steps save their results inside the project folder; analysis starts once it exists.",
    "项目名称": "Project name",
    "例如 GenoPhe3D-Project-20260920": "e.g. GenoPhe3D-Project-20260920",
    "保存位置": "Location",
    "项目文件夹": "Project folder",
    "提示：项目名称推荐使用英文、数字与连字符（跨系统路径兼容更好）；保存位置默认在用户主目录下的 GenoPhe3D，可直接使用或另选。":
        "Tip: use letters, digits and hyphens in the project name for the best cross-platform "
        "compatibility; the location defaults to GenoPhe3D in your home folder.",
    "请填写项目名称。": "Please enter a project name.",
    r"项目名称不能包含 \ / : * ? \" < > | 这些字符。":
        r"A project name cannot contain \ / : * ? \" < > |",
    "请选择保存位置。": "Please choose a location.",
    "该文件夹已存在，将直接打开这个已有项目（不会删除里面的文件）。":
        "This folder already exists and will be opened as an existing project (nothing is deleted).",
    "项目名称含非英文字符：可以继续，但推荐使用英文名称。":
        "The name contains non-ASCII characters; that works, but an English name is recommended.",
    "无法创建项目文件夹：{error}": "Cannot create the project folder: {error}",
    "项目文件夹不可用：{path}": "Project folder is not usable: {path}",
    "创建并进入": "Create & continue",
    "打开项目": "Open project",
    "退出": "Quit",
    "当前项目": "Current project",
    "四步分析的结果都保存在项目文件夹里": "All four steps save results inside the project folder",
    "新建或切换项目…": "New / switch project…",
    "打开项目文件夹": "Open project folder",
    "未命名": "Untitled",
    # ---- Step 1 其它中间结果 ----
    "整体掩膜": "Full mask",
    "整体抠图": "Full cutout",
    "全部斑纹": "All patterns",
    "全部斑纹色块": "All pattern patches",
    "浅色斑纹": "Light patterns",
    "浅色斑纹色块": "Light pattern patches",
    "深色斑纹色块": "Dark pattern patches",
    # ---- 示例数据（Demo） ----
    "示例数据": "Demo data",
    "用软件自带的示例照片与数据填好这一页的路径":
        "Fill this page with the bundled sample photos and data",
    "用软件自带的示例数据填好这一页的路径":
        "Fill this page with the bundled sample data",
    "用软件自带的示例基因型与表型填好这一页的路径":
        "Fill this page with the bundled sample genotypes and phenotypes",
    "用软件自带的示例模型、SHAP 表与 GWAS 结果填好这一页的路径":
        "Fill this page with the bundled models, SHAP table and GWAS results",
    "已填入示例数据：20 张示例照片（结果写入 demo/step1）":
        "Demo data filled in: 20 sample photos (results go to demo/step1)",
    "已填入示例数据：示例区域表 + 软件自带色卡基准":
        "Demo data filled in: sample region table + bundled colour-card reference",
    "已填入示例数据：参考群体 + 候选群体 + 已训练模型（可直接预测）":
        "Demo data filled in: reference and candidate sets plus a trained model",
    "已填入示例数据：示例 SHAP 表 + 抽样 GWAS 结果（可直接绘图）":
        "Demo data filled in: sample SHAP table and sampled GWAS results",
    "固定资产已安装到 {path}": "Fixed assets installed to {path}",
    "示例数据已安装到 {path}": "Demo data installed to {path}",
    "已自动填入第一步生成的区域表：{name}":
        "Region table from step 1 filled in automatically: {name}",
    "已把第一步生成的区域表填入第二步：{path}":
        "Step 1 region table passed to step 2: {path}",
    "默认校正使用软件自带的基准区域表、实测 Lab 与标准色卡（随软件安装）":
        "Default calibration uses the bundled reference region table, measured Lab values and "
        "colour card shipped with the app",
    "环境检测超时": "Environment check timed out",
    "环境检测无输出": "Environment check produced no output",
    "无法启动解释器：{exc}": "Cannot start the interpreter: {exc}",
    "退出码 {code}": "exit code {code}",
    "环境检测解析失败：{exc}": "Failed to parse the environment check: {exc}",

    # ---- 通用模板 ----
    "{label}：{value}": "{label}: {value}",
    " · 已生成 region_data.csv": " · region_data.csv written",
    " · 已生成 pred_calibrated.tsv": " · pred_calibrated.tsv written",
    "Step 1 图像分割": "Step 1 Image segmentation",
    "Step 2 颜色校正": "Step 2 Colour calibration",
    "Step 3 表型预测": "Step 3 Phenotype prediction",
    "Step 3 预测准确性评估": "Step 3 Accuracy evaluation",
    "Step 4 SHAP 计算": "Step 4 SHAP",
    "Step 4 SHAP 热图": "Step 4 SHAP heatmap",
    "Step 4 Top SNP 柱状图": "Step 4 Top SNP bar chart",
    "Step 4 图件绘制": "Step 4 Figure plotting",

    # ---- 首页 / 项目管理 ----
    "项目管理": "Projects",
    "尚未创建项目": "No project yet",
    "项目已就绪": "Project ready",
    "项目相关": "Project",
    "新建项目": "New project",
    "最近项目": "Recent projects",
    "打开过的项目会记在这里，点一下即可继续":
        "Projects you have opened are listed here — click one to continue",
    "创建项目并开始分析": "Create project and start",
    "进入第一步分析": "Go to step 1",
    "关闭项目": "Close project",
    "关闭项目（磁盘上的项目文件未改动）": "Project closed (files on disk untouched)",
    "打开": "Open",
    "定位": "Locate",
    "移除": "Remove",
    "只从列表里移除，不删除磁盘上的项目文件":
        "Only removes it from this list; files on disk are kept",
    "只清空界面上的路径，不会删除项目文件":
        "Only clears the paths in the UI; project files are kept",
    "示例照片": "Sample photos",
    "创建时间": "Created",
    "项目位置": "Project location",
    "项目文件夹已存在 · {size}": "Project folder exists · {size}",
    "项目文件夹尚未创建（第一次运行分析时会自动建立）":
        "Project folder not created yet (it is made when the first step runs)",
    "还没有打开过项目。": "No project opened yet.",
    "文件夹不存在": "Folder missing",
    "请先在首页创建或打开项目": "Create or open a project on the home page first",
    "—— 已打开项目：{name}（{path}） ——": "—— Project opened: {name} ({path}) ——",
    "已关闭项目（磁盘上的项目文件未改动）": "Project closed (files on disk untouched)",
    "项目已就绪：{name}": "Project ready: {name}",
    "任务运行中，请先等待或取消当前任务。":
        "A task is running — wait for it to finish or cancel it first.",
    "四步分析的所有结果都保存在项目文件夹里": "All four steps save their results in the project folder",
    "填写项目名称并选择保存位置；如果文件夹已存在则直接打开它":
        "Enter a project name and choose where to save it; an existing folder is opened as-is",
    "还没有项目。请在下面「新建项目」里填写项目名称与保存位置，创建后四个步骤的输入与输出会自动填好。":
        "No project yet. Use “New project” below to set a name and location; all four steps are then "
        "filled in automatically.",
    "提示：项目名称推荐使用英文、数字与连字符（跨系统路径兼容更好）。创建后第 1 步的输出、后三步的结果目录，以及模型、色卡等内置数据都会自动填好。":
        "Tip: prefer English letters, digits and hyphens in project names (safer across operating "
        "systems). After creation, step 1 output, the other result folders and all bundled model / "
        "colour-card paths are filled in automatically.",

    # ---- 内置数据 ----
    "内置数据": "Built-in data",
    "内置数据与示例数据都放在安装目录里的数据文件夹中，可直接修改或删除":
        "Built-in and demo data live in a data folder inside the install directory — edit or delete "
        "them freely",
    "模型权重、色卡与参考数据都在安装目录下，可直接修改或删除":
        "Model weights, colour card and reference data sit in the install directory and can be edited "
        "or deleted",
    "数据与卸载": "Data & uninstall",
    "恢复内置数据": "Restore built-in data",
    "删除数据目录": "Delete data folder",
    "尚未安装": "Not installed",
    "{count} 项内置数据": "{count} built-in items",
    "{count} 张示例照片": "{count} sample photos",
    "把内置数据与示例数据还原成软件自带的内容（会覆盖对数据目录的修改）":
        "Restore bundled built-in and demo data (overwrites your edits in the data folder)",
    "删除整个数据目录；下次启动时会按需重新安装内置数据":
        "Delete the whole data folder; bundled data is reinstalled when needed",
    "将用软件自带的内容覆盖数据目录里的同名文件（自己替换过的模型或色卡会被覆盖）。\n"
    "项目文件夹与其中的结果不受影响。确定继续吗？":
        "Files in the data folder are overwritten with the bundled copies (your replacement models or "
        "colour cards included). Project folders and results are untouched. Continue?",
    "将删除：{path}\n\n"
    "内置数据会在下次需要时重新安装；项目文件夹和里面的结果不会被删除。":
        "Will delete: {path}\n\nBundled data is reinstalled when next needed; project folders and their "
        "results are not deleted.",
    "内置数据已恢复：{path}（{count} 个文件）":
        "Built-in data restored: {path} ({count} files)",
    "内置数据已就绪：{path}（{count} 个文件）":
        "Built-in data ready: {path} ({count} files)",
    "内置数据安装不完整：{detail}": "Built-in data incomplete: {detail}",
    "内置数据已恢复：{path}": "Built-in data restored: {path}",
    "数据目录已删除：{detail}": "Data folder deleted: {detail}",
    "恢复失败：{detail}": "Restore failed: {detail}",
    "删除失败：{detail}": "Delete failed: {detail}",
    "删除「{install}」与「{data}」即可完全卸载；项目文件夹需要自己按需删除。":
        "Uninstall by deleting “{install}” and “{data}”; project folders are yours to delete as needed.",
    "示例照片目录": "Sample photo folder",
    "只填入软件自带的示例照片目录（图像文件夹）":
        "Fills in the bundled sample photo folder only (the image folder)",
    "已填入示例照片目录：{path}": "Sample photo folder filled in: {path}",
    "示例数据不可用": "Demo data unavailable",
    "没有找到示例照片。可在「系统设置 → 内置数据」里执行恢复。":
        "Sample photos were not found. Use “Settings → Built-in data → Restore” to reinstall them.",
    "把足底实测 Lab、色卡与参考区域表恢复成软件自带的内置数据（不改动输出路径）":
        "Restore the bundled measured Lab, colour card and reference region table (output paths are "
        "kept)",
    "已使用软件自带的内置数据（参考区域表 + 实测 Lab + 色卡）":
        "Using the bundled built-in data (reference region table + measured Lab + colour card)",
    "把参考群体与候选群体的输入恢复成软件自带的内置数据":
        "Restore the reference and candidate inputs to the bundled built-in data",
    "已使用软件自带的内置数据：参考群体 + 候选群体 + 已训练模型（可直接预测）":
        "Using bundled built-in data: reference group + candidate group + trained models (predict "
        "directly)",
    "把模型、SHAP 表与 GWAS 输入恢复成软件自带的内置数据":
        "Restore the model, SHAP table and GWAS inputs to the bundled built-in data",
    "已使用软件自带的内置数据：示例 SHAP 表 + 抽样 GWAS 结果（可直接绘图）":
        "Using bundled built-in data: sample SHAP table + sampled GWAS results (plot directly)",
    "内置数据（模型权重、色卡与参考数据都在安装目录下）":
        "Built-in data (model weights, colour card and reference data live in the install directory)",
    "输出目录：{path}": "Output folder: {path}",

    "可以先点「重新检测」再试；若仍缺失，请把下面的表格与运行日志一起反馈。":
        "Press “Re-check” once more; if dependencies are still missing, send us the table below and the run log.",
    "自检子进程使用的环境：{notes}": "Environment used by the self-check subprocess: {notes}",

    # ---- 关于 / 诊断 ----
    "平台名称": "Platform",
    "软件版本": "Version",
    "四步分析": "Four steps",
    "运行方式": "Runtime",
    "稳定性": "Robustness",
    "图像分割与颜色提取 → 颜色校正 → Multi-ResNet 表型预测 → SHAP 与 GWAS 解释":
        "Image segmentation and colour extraction → colour calibration → Multi-ResNet phenotype "
        "prediction → SHAP and GWAS interpretation",
    "每一步分析都在独立子进程中运行，深度学习框架崩溃不会带走界面":
        "Every step runs in its own subprocess, so a framework crash never takes down the interface",
    "随程序内置环境（{version}）": "Bundled environment ({version})",
    "源码模式 · Python {python}": "Source mode · Python {python}",
    "无法打开设置": "Cannot open settings",
    "系统设置窗口打开失败：{error}":
        "The settings window could not be opened: {error}",
    "无法创建项目：{error}": "Cannot create the project: {error}",
    "无法创建输出目录：{error}": "Cannot create the output folder: {error}",
    "校正结果文件的位置上存在同名目录：{path}\n请换一个文件名或先删除该目录。":
        "A folder with the same name exists where the calibrated file should go: {path}\n"
        "Choose another file name or remove that folder first.",
    "尚未创建项目（在首页「项目管理」里创建）":
        "No project yet (create one on the home page under “Projects”)",
    "选择项目保存位置": "Choose where to save the project",
    "预测与观测匹配样本": "Matched prediction/observation samples",
    "这是一个目录，请指定文件名": "This is a folder — choose a file name",
    "目录不存在，运行时会自动创建": "Folder missing; it will be created when the step runs",
    "目录不可写": "Folder is not writable",
    "将覆盖该文件": "Existing file will be overwritten",
    "[数据] 内置数据不完整：{detail}": "[data] built-in data incomplete: {detail}",
    "[环境检测] 探测子进程未成功：{error}":
        "[env] the detection subprocess did not succeed: {error}",
    "[环境检测] 正常（子进程环境：{notes}）":
        "[env] OK (subprocess environment: {notes})",
    "环境自检未完成 · 可直接运行分析": "Self-check incomplete · analysis still available",
    "环境自检未完成：{error}\n"
    "这是子进程启动时的运行时冲突（OpenMP / 共享内存），不代表缺少依赖，"
    "分析步骤仍可正常运行；可点「重新检测」再试一次。":
        "Self-check did not finish: {error}\n"
        "This is a runtime conflict while starting the helper process (OpenMP / shared memory), "
        "not a missing dependency, and the analysis steps still work. Press “Re-check” to try again.",
    "跳过 shell 兜底（Windows）": "shell fallback skipped (Windows)",
    "{count} 行": "{count} lines",
    "把全部日志复制到剪贴板": "Copy the whole log to the clipboard",
    "清空当前日志显示（不影响已保存的结果）":
        "Clear the log view (saved results are untouched)",
    "[界面] 正在运行任务，界面重建后不再实时刷新进度":
        "[ui] a task is running; the rebuilt interface no longer streams progress",
}
