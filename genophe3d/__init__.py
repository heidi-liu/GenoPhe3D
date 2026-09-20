"""GenoPhe3D — MTRN-iPP 桌面分析平台.

一个跨平台（macOS / Windows / Linux）的桌面端软件，用 Python + PySide6 实现，
封装 MTRN-iPP 四步分析流程：

1. 图像分割与初步颜色提取（YOLO 三部位 + 斑纹分割）
2. 颜色校正（色卡 + 足底实测 Lab → CIE L*a*b* 表型）
3. 基于 Multi-ResNet 的颜色表型预测（Bagging 集成）
4. 模型可解释性（Kernel SHAP）与 GWAS 可视化

模块结构::

    genophe3d.core      配置、参数、进程调度、结果读取
    genophe3d.pipeline  分析脚本（可独立运行的 CLI，也可被界面以子进程调用）
    genophe3d.ui        PySide6 界面（导航、页面、组件、主题）
"""

from __future__ import annotations

from .branding import APP_NAME, APP_VERSION, PIPELINE_NAME

__all__ = ["APP_NAME", "APP_VERSION", "PIPELINE_NAME", "__version__"]

__version__ = APP_VERSION
