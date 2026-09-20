# Lucide 图标（内嵌）

本目录是 GenoPhe3D 使用的图标子集，来源于 [Lucide](https://lucide.dev) 的
`lucide-static` 发行包（版本 1.47.0），许可证见同目录 `LICENSE`（ISC）。

* 每个文件只保留 Lucide 原始的 24×24 图形，渲染时由
  `genophe3d/ui/icons.py` 注入颜色与描边宽度；
* 文件名就是界面里使用的图标名，例如 `icon("folder-open")`、
  `pixmap("dna", 16)`；
* `genophe3d/ui/icons.py` 里的 `_ALIASES` 保留了早期手写图标的名字
  （`refresh` → `refresh-cw`、`external` → `external-link` 等）。

## 更新或新增图标

```bash
# 1. 取官方发行包并解压
curl -sSL https://registry.npmjs.org/lucide-static/latest | grep tarball
curl -sSL <tarball 地址> -o /tmp/lucide-static.tgz
mkdir -p /tmp/lucide && tar -xzf /tmp/lucide-static.tgz -C /tmp/lucide

# 2. 复制需要的图标（文件名即图标名）
cp /tmp/lucide/package/icons/<icon-name>.svg .
cp /tmp/lucide/package/LICENSE .

# 3. 确认渲染正常（离屏截图会用到这些图标）
QT_QPA_PLATFORM=offscreen python tools/ui_screenshot.py /tmp/genophe3d-ui
```

图标体积很小（整个子集约 260 KB），新增时优先复用已有名字，避免同一语义出现
多个图标。
