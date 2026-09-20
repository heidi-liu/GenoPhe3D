# GenoPhe3D 内置数据源

本目录是随安装包分发的**内置数据与示例照片的唯一来源**，由
`tools/gather_payload.py` 原样复制到 `build/stage/payload` 后打进安装包；
程序首次运行时再把它们复制到安装目录下的 `GenoPhe3D-Data` 数据文件夹。

结构：

```
data/
├── builtin/
│   ├── models/                 # 两个 YOLO 分割权重（Step 1）
│   ├── color_calibration/      # 色卡、足底实测 Lab、参考区域表（Step 2）
│   ├── step3/                  # 参考/候选群体基因型与表型 + 已训练模型（Step 3）
│   │   └── models/MTRN_model_1.h5
│   └── step4/                  # SHAP 重要性表 + GWAS 结果（Step 4）
└── demo/step1_images/          # 20 张示例照片（只有照片，分析结果不写这里）
```

说明：

- `builtin/step4/gwas.assoc.txt` 是**抽样后**的 GWAS（保留表头与全基因组覆盖），
  原始数百 MB 的 assoc 文件不进仓库；
- 两个 YOLO 权重（`.pt`）各约 53MB，直接以 Git 提交（未超过 GitHub 单文件 100MB
  上限），无需 Git LFS；
- 想更新内置数据时，直接替换这里的对应文件即可，三个平台会打包同一份内容。
