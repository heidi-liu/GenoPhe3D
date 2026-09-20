# 构建与打包

把 GenoPhe3D 打包成「用户机器上无需安装 Python / conda 即可运行」的安装程序。

## 1. 原理

打包后的程序里有两种运行角色，由同一个可执行文件承担：

| 启动方式 | 作用 |
| --- | --- |
| `GenoPhe3D` | 打开图形界面 |
| `GenoPhe3D --run-pipeline genophe3d.pipeline.xxx …` | 作为分析子进程运行某一步分析 |
| `GenoPhe3D --probe-env` | 输出运行环境自检 JSON |
| `GenoPhe3D --install-data` | 只在安装目录里准备内置数据与示例数据（安装脚本调用） |
| `GenoPhe3D --self-test <目录>` | 离屏渲染首页与四步页面并自检（打包验证用） |

源码运行时，界面用 `python -m genophe3d.pipeline.xxx` 启动子进程；
打包运行时没有独立的 python，于是改为重新启动应用程序本身（见
`genophe3d/core/runtime.py`）。因此 **不要** 在打包版本里给程序指定外部解释器：
设置对话框在打包模式下会把解释器一行显示为「随程序内置（无需配置）」。

### 1.1 安装包里的数据（母本）与运行时的数据目录

安装包内只放一份只读**母本** `genophe3d/resources/payload`，由
`tools/gather_payload.py` 从仓库里的原始位置汇集而成：

```
payload/
  builtin/              模型权重、色卡、参考区域表、参考/候选基因型与表型、
                        已训练模型、SHAP 表、GWAS 结果
  demo/step1_images/    20 张示例照片（示例数据只有照片）
```

程序启动时（或安装脚本执行 `GenoPhe3D --install-data`）把母本复制到**安装目录下的
数据文件夹**，之后界面只用那一份，用户可以随意修改或删除：

| 系统 | 数据目录 |
| --- | --- |
| macOS | `<GenoPhe3D.app 所在目录>/GenoPhe3D-Data`（不写进 .app，避免破坏签名） |
| Windows | `<安装目录>\GenoPhe3D-Data`（安装向导执行 `--install-data`） |
| Linux | `<安装目录>/GenoPhe3D-Data` |

安装目录不可写时自动回退到系统用户数据目录；`GENOPHE3D_DATA_HOME` 可覆盖。
实现见 `genophe3d/core/datastore.py`。卸载时删除安装目录即可；Windows 安装包的
卸载程序用 `[UninstallDelete]` 一并清掉数据目录与便携配置。

## 2. 构建环境准备

```bash
conda env create -f environment.yml
conda activate genophe3d
pip install pyinstaller
```

没有 conda 时也可以用 pip 建一个干净环境（CI 就是这么做的）：

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-build.txt
```

确认构建环境可用：

```bash
python -c "import PySide6, PyInstaller, torch, tensorflow, ultralytics, shap; print('ok')"
```

> **依赖版本请固定**（`environment.yml` / `requirements-build.txt` 里的版本号）。
> PyInstaller 打包深度学习框架时，换版本是最容易出问题的一类改动；
> `packaging/GenoPhe3D.spec` 里的体积裁剪项（见第 6 节）已经验证可用，
> 除非有充分理由不要再动它。

## 2.1 一次生成 macOS / Windows / Linux（推荐用 CI）

PyInstaller **不能跨平台打包**：Windows 包必须在 Windows 上打，Linux 包必须在
Linux 上打（macOS 上也无法交叉编译）。仓库里已经准备好 GitHub Actions 工作流
`.github/workflows/build-desktop.yml`：

* 手动触发：仓库 Actions → **Build desktop packages** → Run workflow；
* 打 tag 触发：`git tag v1.0.0 && git push origin v1.0.0`，构建完成后三个平台的
  安装包会自动挂到 GitHub Release 上；
* 产物：`GenoPhe3D-<版本>-macOS.dmg`、`GenoPhe3D-<版本>-win64-setup.exe`、
  `GenoPhe3D-<版本>-linux-<架构>.tar.gz`。

工作流用 `pip install -r requirements-build.txt` 安装固定版本的依赖，
然后调用与本地完全相同的三个构建脚本，保证「本地怎么打、CI 就怎么打」。

## 3. macOS

```bash
packaging/build_macos.sh
# 指定解释器：GENOPHE3D_PYTHON=/path/to/python packaging/build_macos.sh
# 只要 .app，不做 DMG（改代码频繁时更快）：GENOPHE3D_SKIP_DMG=1 packaging/build_macos.sh
```

脚本依次完成：

1. 用 Qt 渲染矢量图标 → `build/assets/GenoPhe3D.icns`（直接写 ICNS 容器，不依赖 iconutil）；
2. 运行 `tools/gather_payload.py`，把模型权重、色卡、参考数据与示例照片汇集到
   `build/stage/payload`；
3. 运行 PyInstaller 生成 `dist/GenoPhe3D.app`；
4. 清理扩展属性并做临时签名（`codesign --sign -`）；
5. 打包成 `dist/GenoPhe3D-<版本>-macOS.dmg`（内含「应用程序」软链接与安装说明）。

产物：

```
dist/GenoPhe3D.app
dist/GenoPhe3D-1.0.0-macOS.dmg
```

> 注意：**不要在别人正在使用 `dist/GenoPhe3D.app` 时重新构建**。PyInstaller 会
> 直接重写这个目录，正在运行的实例随后再导入任何模块都会失败，报
> `zlib.error: Error -3 while decompressing data: incorrect header check` 之类的
> 归档错误。先让对方退出程序（或改用另一份拷贝）再构建。

### 分发给他人时的签名与公证

临时签名只能保证「本机可以打开」。把 DMG 发给别人时，对方首次打开需要在
访达里右键 →「打开」，或执行：

```bash
xattr -dr com.apple.quarantine /Applications/GenoPhe3D.app
```

要彻底消除提示，需要 Apple 开发者账号：

```bash
codesign --force --deep --options runtime --timestamp \
  --entitlements packaging/entitlements.plist \
  --sign "Developer ID Application: <你的名字> (TEAMID)" dist/GenoPhe3D.app

xcrun notarytool submit dist/GenoPhe3D-1.0.0-macOS.dmg \
  --apple-id <账号> --team-id <TEAMID> --password <专用密码> --wait

xcrun stapler staple dist/GenoPhe3D-1.0.0-macOS.dmg
```

### Apple Silicon 与 Intel

构建产物与构建机的架构一致（Apple Silicon 上是 arm64）。
如需 Intel 版本，请在 x86_64 环境（或 Rosetta 下的 x86_64 Python）中重新执行脚本；
由于依赖含原生扩展，无法用 `--target-arch universal2` 直接产出通用二进制。

## 4. Windows

```bat
packaging\build_windows.bat
set GENOPHE3D_PYTHON=C:\path\to\python.exe && packaging\build_windows.bat
```

生成 `dist\GenoPhe3D\GenoPhe3D.exe`（绿色版）。
若已安装 [Inno Setup 6](https://jrsoftware.org/isdl.php)，脚本会自动再生成安装包：

```
dist\GenoPhe3D-1.0.0-win64-setup.exe
```

安装包会创建开始菜单快捷方式、可选桌面图标，并带卸载程序（`installer_windows.iss`）。
注意：Intel/AMD 与 ARM Windows 需要分别在对应架构的环境里构建。

安装向导默认是英文界面。若要中文向导，把 Inno Setup 的中文语言包
`ChineseSimplified.isl` 放到 Inno Setup 安装目录的 `Languages\` 下，
再取消 `installer_windows.iss` 中 `[Languages]` 一行的注释。

## 5. Linux

```bash
packaging/build_linux.sh
# 产物：dist/GenoPhe3D/GenoPhe3D 与 dist/GenoPhe3D-<版本>-linux-<架构>.tar.gz
```

脚本会额外生成 `GenoPhe3D.desktop`、图标与 `install.sh`；解压后执行
`./GenoPhe3D/install.sh` 即安装到 `~/.local/GenoPhe3D`（无需 root），
应用菜单里会出现 GenoPhe3D，内置数据目录为
`~/.local/GenoPhe3D/GenoPhe3D-Data`，删掉这个目录即完成卸载。

如需 AppImage，可在产物目录上使用 `appimagetool`：

```bash
appimagetool dist/GenoPhe3D dist/GenoPhe3D-1.0.0-x86_64.AppImage
```

## 6. 打包内容与体积

`packaging/GenoPhe3D.spec` 会把下面这些内容打进程序包：

* `genophe3d/` 全部代码与 `genophe3d/resources`（图标 + 安装包母本 `payload`）；
  其中 `resources/icons/lucide` 是内嵌的 Lucide 图标子集（约 300 KB）；
* `build/stage/payload`（内置数据 + 示例照片，约 152 MB：两个 YOLO 权重 106 MB、
  参考数据 16 MB、示例照片 27 MB、抽样后的 GWAS 结果）；
* 深度学习与科学计算依赖（PyTorch、TensorFlow、Ultralytics、SHAP、scikit-learn、
  OpenCV、Matplotlib、h5py 等）。

安装包体积以 GB 计属正常现象（TensorFlow + PyTorch 本身就超过 1 GB）。spec 里做了
这些裁剪（见 `_drop_reason`），macOS 上由 1.7 GB 降到约 1.0 GB：

* 不再用 `collect_all()`——它会把 `.py` 源码再复制一份当数据文件（多出上百 MB），
  改成 `collect_data_files()` + `collect_dynamic_libs()` + `collect_submodules()`；
* 丢掉 `libtensorflow_cc.*`（macOS 上 535 MB，只有 TensorFlow C++ API 用得到，
  Python 端不需要）；
* 丢掉 TensorFlow Lite、TensorFlow 头文件、各种 `test/tests/testing` 目录、
  matplotlib 示例数据、`.a/.h/.c/.pyi` 等运行时用不到的文件。

想继续减小体积，可考虑拆分「只做分割/校正」的精简版与「含预测/解释」的完整版，
或把 TensorFlow 换成推理时的 SavedModel 运行时。

## 7. 验证清单

构建完成后先跑自动验证脚本：

```bash
packaging/verify_macos.sh                 # 默认检查 dist/GenoPhe3D.app
```

它会依次检查版本、打包内的分析环境、**内置数据安装**（`--install-data` 后逐项核对
文件与示例照片数量）、分析子进程通道（真实跑一次 Step 2）、TensorFlow/Keras 通道
（真实跑一次 Step 3，训练 1 个子模型 1 轮）以及首页 + 四步界面的离屏渲染。
验证全程在临时目录里进行，不会动用户的配置与数据。也可以手工执行下面几项：

```bash
# 1. 程序能启动（macOS）
open dist/GenoPhe3D.app

# 2. 环境自检（打包内环境应包含 torch/tensorflow/ultralytics/shap）
dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D --probe-env | python -m json.tool

# 3. 内置数据与示例数据安装到指定目录（这里用环境变量指向临时目录）
GENOPHE3D_DATA_HOME=/tmp/gp3d-data dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D --install-data
ls /tmp/gp3d-data/builtin/models

# 4. 分析子进程可复现（Step 2 只需几秒，直接用装好的内置数据）
dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D --run-pipeline genophe3d.pipeline.color_calibration \
  --all /tmp/gp3d-data/builtin/color_calibration/region_data_reference.csv \
  --real /tmp/gp3d-data/builtin/color_calibration/real_sorted.txt \
  --color-card /tmp/gp3d-data/builtin/color_calibration/color_card.txt --out /tmp/out.tsv

# 5. TensorFlow / Keras 可复现（Step 3，用内置数据训练 1 个子模型 1 轮）
dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D --run-pipeline genophe3d.pipeline.mtrn_resnet \
  --mode predict \
  --ref_snp /tmp/gp3d-data/builtin/step3/train_genotype_transposed_top2000.txt \
  --ref_phe /tmp/gp3d-data/builtin/step3/new_train_lab_phe.txt \
  --cand_snp /tmp/gp3d-data/builtin/step3/test_genotype_transposed_top2000.txt \
  --output /tmp/step3 --n_models 1 --epochs 1 --batch_size 64

# 6. 界面离屏自检（打包验证用，会输出首页与四个步骤页面的截图）
dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D --self-test /tmp/genophe3d-ui
```

界面里再跑一遍 Step 1（20 张示例图片约几分钟），确认进度条、日志与结果卡片都正常。

## 8. 常见问题

**打包后点「开始运行」提示无法启动进程**
说明子进程没有走 `--run-pipeline` 分支。检查 `genophe3d/core/runtime.py` 是否被正确打包，
以及 `JobRunner._start_current` 里是否误把 argv[0] 替换成了外部解释器。

**缺少 `ultralytics/cfg` 或 YOLO 报 `default.yaml` 找不到**
spec 中已用 `collect_all("ultralytics")` 收集配置；若自行裁剪 spec，请保留这部分。

**TensorFlow 报 `Could not load library` / 符号缺失**
多为构建机与目标机 CPU 指令集不一致，或打包时混入了不同来源的 TF 版本；
请在干净环境里重新建环境再打包。

**Step 3 / Step 4 一点「开始运行」就报 `ImportError: cannot import name 'applications'
from partially initialized module 'keras'`**
这是打包裁剪过度导致的：Keras 2.15 的 `keras/__init__.py` 里有
`from keras import applications`，一旦 spec 的 `excludes` 里写了
`"keras.applications"`，冻结后的程序里 `import keras` 就会失败，
而 `from tensorflow.keras import layers` 又依赖它，于是 Step 3（表型预测）与
Step 4（模型解释）都在加载模块阶段就退出。删掉这条排除项重新打包即可；
`genophe3d/core/env_check.py` 现在会显式探测 `keras`，界面的依赖自检会提前显示
「缺少：Keras」，不必等到点运行才发现。

**环境自检显示 TensorFlow 正常，但 Step 3/4 仍然报导入错误**
`import tensorflow` 与 `import keras` 是两条路径（TensorFlow 2.15 里
`tensorflow.keras` 是惰性加载的）。自检把两者都算进 Step 3/4 的依赖，
若自行改动 `STEP_MODULES`，请注意不要只留 `tensorflow`。

**macOS 上分析子进程没有输出协议行（进度条不动）**
窗口模式打包的程序可能没有标准输出。`runtime.ensure_std_streams()` 会自动把
文件描述符重新包装；若仍有问题，检查启动子进程时是否保留了管道。

**首选项里的 Python 解释器是灰的**
这是预期行为：打包版本自带分析环境，不需要外部解释器。

**打包后界面报 `No module named 'genophe3d.app'`**
说明源码里有语法错误，PyInstaller 分析阶段把它标成 `invalid module` 跳过了。
`packaging/build_macos.sh` 现在会先跑一次 `compileall`，这类问题会在构建开始时就
报出来；手工构建时可以先执行 `python -m compileall -q genophe3d`。

**环境自检偶发 `OMP: System error #0` / `Can't open SHM`**
PyTorch 与 TensorFlow 各带一套 OpenMP 运行时，放在同一个进程里偶尔会因共享内存
竞争而崩溃（与分析依赖是否齐全无关）。现在自检按 `PROBE_GROUPS` 分成三个子进程
（基础库 / PyTorch 系 / TensorFlow 系），每个子进程只加载一类框架，并在子进程里
默认 `KMP_USE_SHM=FALSE`；若仍撞上冲突会自动重试一次。注意在受限沙箱里运行
（如某些 CI）可能因禁止 POSIX 共享内存而误报，属于环境限制而非程序缺陷。
