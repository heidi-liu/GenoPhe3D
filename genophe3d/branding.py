"""应用标识与全局文案常量。"""

from __future__ import annotations

APP_NAME = "GenoPhe3D"
APP_NAME_CN = "基因型—表型三维分析平台"
PIPELINE_NAME = "MTRN-iPP"
APP_VERSION = "1.0.0"
APP_ORGANIZATION = "GenoPhe3D"

WINDOW_DEFAULT_SIZE = (1360, 900)
#: 最小窗口：英文界面文案更长（侧栏 296px + 内容），比中文多留一些宽度
WINDOW_MIN_SIZE = (1180, 780)

STEP_TITLES = {
    1: ("图像分割", "Image Segmentation"),
    2: ("颜色校正", "Color Calibration"),
    3: ("表型预测", "Phenotype Prediction"),
    4: ("模型解释", "Model Interpretation"),
}

#: 每个步骤的代表图标（Lucide 名称，见 ``genophe3d/ui/icons.py``）
STEP_ICONS = {
    1: "scan-line",
    2: "palette",
    3: "brain-circuit",
    4: "chart-network",
}

STEP_PAGE_TITLES = {
    1: ("Step 1  图像分割与初步颜色提取", "Image Segmentation and Initial Color Extraction"),
    2: ("Step 2  颜色校正", "Color Calibration"),
    3: ("Step 3  颜色表型预测", "Phenotype Prediction"),
    4: ("Step 4  模型解释与 GWAS 可视化", "Model Interpretation"),
}
