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
```

`environment.yml` 里的版本与 `requirements-build.txt` 完全一致，装好就能直接打包，
不用再单独装 PyInstaller（conda 只负责 python 与 pip，其余依赖统一走 pip，
保证和 CI 装出来的一模一样）。

没有 conda 时也可以用 pip 建一个干净环境（CI 就是这么做的，唯一步骤就是装依赖）：

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-build.txt
```

确认构建环境可用：

```bash
python -c "import PySide6, PyInstaller, torch, tensorflow, ultralytics, shap; print('ok')"
```

> **依赖版本请固定**（`environment.yml` / `requirements-build.txt` 里的版本号，
> 两个文件必须同步改）。
> PyInstaller 打包深度学习框架时，换版本是最容易出问题的一类改动；
> `packaging/spec/` 里的体积裁剪项（见第 6 节）已经验证可用，
> 除非有充分理由不要再动它。

## 2.1 一次生成 macOS / Windows / Linux（推荐用 CI）

PyInstaller **不能跨平台打包**：Windows 包必须在 Windows 上打，Linux 包必须在
Linux 上打（macOS 上也无法交叉编译）。仓库里已经准备好 GitHub Actions 工作流
`.github/workflows/build-desktop.yml`：**一个工作流 + 三个平台各一份 spec**。

```
packaging/spec/
├── _common.py       三平台完全一致的部分（收哪些包、丢哪些文件、hidden imports）
├── macos.spec       → dist/GenoPhe3D.app（build_macos.sh 再打成 .dmg）
├── windows.spec     → dist/GenoPhe3D/GenoPhe3D.exe（build_windows.py 再做安装包）
└── linux.spec       → dist/GenoPhe3D/GenoPhe3D（build_linux.sh 再打成 tar.gz）
```

平台特有的部分（`.app`/`BUNDLE`、`.icns`/`.ico`、entitlements、strip）只写在
各自的 spec 里：改 macOS 的配置不会顺带影响 Windows / Linux。

* 手动触发：仓库 Actions → **Build desktop packages** → Run workflow。
  可以只选一个平台构建（`platforms` 输入，调某个平台时不用等另外两个），
  也可以勾选 `verify_full` 让产物自检额外真跑一遍 Step 2 / Step 3；
* 打 tag 触发：`git tag v1.0.0 && git push origin v1.0.0`。三个平台**都**构建成功后，
  由独立的 release job 一次性挂到 GitHub Release（不会出现「半套安装包」）；
* 运行环境：macOS（`macos-15`，Apple Silicon）、Windows（`windows-2025`，x64）、
  Linux（`ubuntu-22.04`，glibc 更老，产物兼容性更好）；
* 三个平台各一个 job，各用该平台的原生 shell（macOS / Linux 用 bash，Windows 用
  pwsh），没有 `if: runner.os == ...` 这类跨平台分支，也没有在 Windows 上跑 bash；
* 产物：

  | 平台 | 文件 |
  | --- | --- |
  | macOS | `GenoPhe3D-<版本>-macOS.dmg` |
  | Windows | `GenoPhe3D-<版本>-win64-setup.exe`、`GenoPhe3D-<版本>-win64-portable.zip` |
  | Linux | `GenoPhe3D-<版本>-linux-x86_64.tar.gz` |

工作流用 `pip install -r requirements-build.txt` 安装固定版本的依赖，
然后调用与本地完全相同的三个构建脚本，保证「本地怎么打、CI 就怎么打」。
每个 job 的步骤顺序一致，任何一步不满足就在那一步失败并打印原因：

1. `python tools/ci_check.py configs` —— 工作流 YAML 与三份 spec 可解析，且每个 spec
   都被对应的构建脚本引用（见第 8 节的「spec 被覆盖」事故）；
2. `python tools/check_repo_hygiene.py --ci` —— 构建必需文件都已入库，避免
   「构建到一半才发现缺 `data/`」；
3. 安装固定版本依赖（Windows / Linux 用 CPU 版 torch，避免拖进 2.5 GB 的 CUDA 运行库）；
4. `python tools/ci_check.py env` + `specs` —— 分组导入依赖（缺哪个点名）、确认 torch 不是
   CUDA 版，再用桩类干跑三份 spec 的代码体（于是**在 macOS 的 job 里也能发现
   windows.spec / linux.spec 的写法错误**：`compile()` 查得出语法错，查不出 NameError
   这类「编译得过、执行才炸」的问题）；
5. 调用构建脚本（macOS / Linux 是 `.sh`，Windows 是 `packaging/build_windows.py`）；
6. `python tools/ci_check.py artifacts "<模式>"` —— 按文件名逐个核对产物，缺文件当场报错，
   不再拖到 upload-artifact 才出现「No files were found」；
7. `packaging/verify_bundle.py` —— 自检产物（版本、打包内依赖、内置数据安装、界面离屏渲染）；
8. 上传 artifact（`if-no-files-found: error`）；失败时额外上传 `build/logs/` 与
   `build/verify/`，方便直接定位。

工作流里用到的 Action 都是 Node 24 版本（`actions/checkout@v7`、
`actions/setup-python@v7`、`actions/upload-artifact@v7`、`actions/download-artifact@v8`、
`softprops/action-gh-release@v3`），日志里不会再出现 Node 20 的弃用提示。

## 3. macOS

```bash
packaging/build_macos.sh
# 指定解释器：GENOPHE3D_PYTHON=/path/to/python packaging/build_macos.sh
# 只要 .app，不做 DMG（改代码频繁时更快）：GENOPHE3D_SKIP_DMG=1 packaging/build_macos.sh
```

脚本依次完成（每一步失败都会立刻中断并打印原因）：

1. 检查构建依赖（PySide6 + PyInstaller）并读取版本号；
2. 用 Qt 渲染矢量图标 → `build/assets/GenoPhe3D.icns`（直接写 ICNS 容器，不依赖 iconutil）；
3. `compileall` 预检：源码语法错误在这里就暴露，不会拖到进包之后；
4. 运行 `tools/gather_payload.py`，把模型权重、色卡、参考数据与示例照片汇集到
   `build/stage/payload`；
5. 运行 PyInstaller（配置是 `packaging/spec/macos.spec`）生成 `dist/GenoPhe3D.app`，
   完整日志写在 `build/logs/pyinstaller-*.log`；
6. 精简动态库符号、清理扩展属性并做临时签名（`codesign --sign -`）；
7. 跑一次 `GenoPhe3D --version`，先确认打出来的程序能启动；
8. 打包成 `dist/GenoPhe3D-<版本>-macOS.dmg`（内含「应用程序」软链接与安装说明），
   并核对 DMG 确实生成、最后打印各产物体积。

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
packaging\build_windows.bat                       :: 完整构建（含 Inno Setup 安装包）
packaging\build_windows.bat --skip-installer      :: 只要绿色版目录 + 便携 zip
packaging\build_windows.bat --require-installer   :: 找不到 Inno Setup 就报错
set GENOPHE3D_PYTHON=C:\path\to\python.exe && packaging\build_windows.bat
```

产物：

```
dist\GenoPhe3D\GenoPhe3D.exe                    绿色版目录（可直接运行）
dist\GenoPhe3D-1.0.0-win64-setup.exe            Inno Setup 安装包
dist\GenoPhe3D-1.0.0-win64-portable.zip         便携压缩包（顶层是 GenoPhe3D\）
```

`build_windows.bat` 只是一层薄封装，真正的逻辑在 `packaging/build_windows.py`：
`cmd.exe` 对换行符（CRLF/LF）、`for /f`、延迟展开与代码页都很敏感，一旦解析出岔子
会出现「脚本没真正执行、却返回成功」的情况 —— CI 会一路绿灯走到最后一步才报
`No files were found with the provided path: dist/GenoPhe3D-*-win64-setup.exe`。
换成 Python 之后，每一步都显式检查退出码与产物，失败立刻带着原因中断。

脚本依次完成（每一步失败都会立刻中断并打印原因）：

1. 检查构建依赖（PySide6 + PyInstaller）并读取版本号；
2. 生成 `build\assets\GenoPhe3D.ico`；
3. `tools/gather_payload.py` 汇集母本，并核对体积与示例照片数量是否合理；
4. PyInstaller（配置是 `packaging/spec/windows.spec`）打包到 `dist\GenoPhe3D\`，
   完整日志写在 `build\logs\build-windows-*.log`；
5. 跑一次 `GenoPhe3D.exe --version`：先确认程序能起来，再去压几十分钟的安装包；
6. 找 [Inno Setup 6](https://jrsoftware.org/isdl.php) 的 `ISCC.exe` 编译安装包。
   查找顺序：`GENOPHE3D_ISCC` → `PATH` → `%ProgramFiles(x86)%\Inno Setup 6` →
   Chocolatey 安装目录 → 注册表（含 WOW6432Node）。找不到时默认只警告并生成绿色版；
   加 `--require-installer`（CI 默认打开，`CI=true` 时也强制）则直接报错，
   避免「少了一个安装包还静默通过」；
7. 生成便携 zip（顶层保留 `GenoPhe3D\` 目录）；
8. 打印所有产物的体积清单。

没有 Inno Setup 时先装一个：

```powershell
choco install innosetup -y            # 或 winget install -e --id JRSoftware.InnoSetup
```

安装包会创建开始菜单快捷方式、可选桌面图标，并带卸载程序（`installer_windows.iss`）。
`installer_windows.iss` 里的路径都通过 `/D` 传入，所以既可以被脚本调用，
也可以在该目录下直接 `ISCC.exe installer_windows.iss` 手动编译。

注意：Intel/AMD 与 ARM Windows 需要分别在对应架构的环境里构建。

安装向导默认是英文界面。若要中文向导，把 Inno Setup 的中文语言包
`ChineseSimplified.isl` 放到 Inno Setup 安装目录的 `Languages\` 下，
再取消 `installer_windows.iss` 中 `[Languages]` 一行的注释。

## 5. Linux

```bash
packaging/build_linux.sh
# 产物：dist/GenoPhe3D/GenoPhe3D 与 dist/GenoPhe3D-<版本>-linux-<架构>.tar.gz
```

脚本会先做 `compileall` 预检、核对安装包母本，再用 `packaging/spec/linux.spec`
打包，之后跑一次 `--version` 确认程序能启动；日志写在 `build/logs/`。
随后额外生成 `GenoPhe3D.desktop`、
图标与 `install.sh`；解压后执行
`./GenoPhe3D/install.sh` 即安装到 `~/.local/GenoPhe3D`（无需 root），
应用菜单里会出现 GenoPhe3D，内置数据目录为
`~/.local/GenoPhe3D/GenoPhe3D-Data`，删掉这个目录即完成卸载。

如需 AppImage，可在产物目录上使用 `appimagetool`：

```bash
appimagetool dist/GenoPhe3D dist/GenoPhe3D-1.0.0-x86_64.AppImage
```

## 6. 打包内容与体积

`packaging/spec/` 下的三份 spec（共用 `_common.py`）会把下面这些内容打进程序包：

* `genophe3d/` 全部代码与 `genophe3d/resources`（图标 + 安装包母本 `payload`）；
  其中 `resources/icons/lucide` 是内嵌的 Lucide 图标子集（约 300 KB）；
* `build/stage/payload`（内置数据 + 示例照片，约 152 MB：两个 YOLO 权重 106 MB、
  参考数据 16 MB、示例照片 27 MB、抽样后的 GWAS 结果）；
* 深度学习与科学计算依赖（PyTorch、TensorFlow、Ultralytics、SHAP、scikit-learn、
  OpenCV、Matplotlib、h5py 等）。

安装包体积以 GB 计属正常现象（TensorFlow + PyTorch 本身就超过 1 GB）。
`_common.py` 里做了这些裁剪（见 `drop_reason()`），macOS 上由 1.7 GB 降到约 1.0 GB：

* 不再用 `collect_all()`——它会把 `.py` 源码再复制一份当数据文件（多出上百 MB），
  改成 `collect_data_files()` + `collect_dynamic_libs()` + `collect_submodules()`；
* 丢掉 `libtensorflow_cc.*`（macOS 上 535 MB，只有 TensorFlow C++ API 用得到，
  Python 端不需要）；
* 丢掉 TensorFlow Lite、TensorFlow 头文件、各种 `test/tests/testing` 目录、
  matplotlib 示例数据、`.a/.h/.c/.pyi` 等运行时用不到的文件。

想继续减小体积，可考虑拆分「只做分割/校正」的精简版与「含预测/解释」的完整版，
或把 TensorFlow 换成推理时的 SavedModel 运行时。

## 7. 验证清单

构建完成后先跑自动验证脚本（macOS / Windows / Linux 通用）：

```bash
python packaging/verify_bundle.py dist/GenoPhe3D/GenoPhe3D.exe             # Windows
python packaging/verify_bundle.py dist/GenoPhe3D/GenoPhe3D                 # Linux
python packaging/verify_bundle.py dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D

packaging/verify_macos.sh      # macOS 上的快捷方式：默认加上 --full 的完整回归
```

`verify_bundle.py` 依次检查：

1. `--version`：程序能启动，且版本号与 `genophe3d/branding.py` 一致；
2. `--probe-env`：打包内的分析环境（NumPy / PyTorch / TensorFlow / ultralytics / SHAP …），
   缺哪个模块会直接点名；
3. `--install-data`：内置数据与示例照片能装进数据目录（逐项核对，不只看目录是否存在）；
4. `--self-test`：离屏渲染首页、四个步骤页面、设置与关于对话框；
5. `--full`：再真跑一次 Step 2（颜色校正）与 Step 3（表型预测，训练 1 个子模型 1 轮）。

验证全程在临时目录里进行（`--work` 可指定），不会动用户的配置与数据。
受限环境（例如某些沙箱）里 OpenMP / 共享内存可能让第 2 项误报，这时可以加
`--lax` 只警告不中断；CI 里的自检默认是严格的。也可以手工执行下面几项：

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

**CI 在「构建」那一步立刻失败，日志里写着 `Spec file ... is not a valid Python script`**
说明 `packaging/spec/*.spec` 已经不是 spec 了。2026-09-20 三个平台同时失败的
就是这个原因：`packaging/GenoPhe3D.spec` 被**整个工作流 YAML 覆盖**（内容与
`.github/workflows/build-desktop.yml` 一字不差）—— 构建脚本和工作流本身都没问题，
只有 PyInstaller 拿到一份 YAML，于是每个平台都在打包那一步立刻退出。

现在由 `tools/ci_check.py configs` 在构建之前挡住这类事故：三份 spec 逐个
`compile()`，要求内容里有 `Analysis(`、不像工作流 YAML，并且确实被对应的构建脚本
引用；本机构建脚本与 CI 都会先跑它。手工排查：

```bash
python tools/ci_check.py configs                            # 配置自检
python tools/ci_check.py specs                              # 干跑三份 spec（需已装依赖）
head -5 packaging/spec/macos.spec                           # 第一行应是 # -*- mode: python -*- 
grep -rn "packaging/spec/" packaging/*.sh packaging/*.py    # 各构建脚本引用的是哪份 spec
```

**CI 在「配置自检」就失败，提示 `build-desktop.yml：job xxx 缺少 runs-on:`**
这一层检查跑在**装依赖之前**（那时没有 PyYAML），走的是纯标准库的结构检查：
按缩进切出 `jobs:` 下面的二级键，再逐个确认 job 里有 `runs-on:` / `steps:`，
并核对工作流里引用的脚本确实存在。改工作流缩进、给 job 改名、删掉某个平台的 job、
引用不存在的脚本，都会在这里被点名报出来（报错信息里带具体的 job 名）。

**CI 报 `No files were found with the provided path: dist/GenoPhe3D-*-win64-setup.exe`**
这不是 upload-artifact 的问题，而是「构建脚本没有真正产出文件」。早期 Windows
构建走 `cmd.exe /c packaging\build_windows.bat`，批处理一旦被换行符（CRLF/LF）、
`for /f`、延迟展开或代码页弄乱，就可能根本没执行到 PyInstaller，却仍然返回 0，
于是工作流一路绿灯走到最后一步才报「找不到文件」。现在：

* 构建逻辑在 `packaging/build_windows.py` 里逐步检查退出码与产物（找不到 `ISCC.exe`、
  PyInstaller 没产出 exe、母本不完整……都会当场报错）；
* 工作流在上传前用 `tools/ci_check.py artifacts "<模式>"` 逐个核对 `dist/`，缺哪个就报哪个；
* 失败时还会把 `build/logs/` 里的完整日志上传成 `<artifact>-logs`。

`.gitattributes` 里也固定了 `*.bat / *.cmd / *.iss` 一律按 CRLF 检出，
避免在 macOS/Linux 上改过之后 Windows 检出成 LF。

**Windows CI 报 `--install-data 超时（超过 1800 秒）`，日志里什么都没有**
这不是「慢」，是「卡住」，而且**根因是编码**：冻结后的 Windows 产物即使带
`PYTHONIOENCODING=utf-8`，`sys.stdout` 仍然是系统代码页（英文 Runner 上是 cp1252），
`--install-data` 要打印「`==> 安装内置数据与示例照片：…`」这种中文进度，`print`
直接抛 `UnicodeEncodeError`。窗口模式（`console=False`）下这个未处理异常会变成
PyInstaller 的对话框等人点「确定」—— CI 上没人点，进程挂到 30 分钟超时；而验证脚本
原来要等子进程结束才打印它的输出，于是异常内容一个字都没留下。macOS / Linux 默认
UTF-8，所以只有 Windows 中招。

现在从四个地方一起处理：

* `genophe3d/core/runtime.py::ensure_std_streams()` 除了补流，还负责**编码**：输出到
  管道 / 文件时统一 UTF-8（读取那一侧本来就按 UTF-8 解码：`env_check`、
  `verify_bundle.py`、界面里的任务日志），输出到真正的控制台则保留用户代码页、
  只把错误处理放宽成 `errors="replace"`（GBK 控制台里宁可显示 `?`，也不要因为一行
  中文崩掉）。这一处覆盖所有中文输出：分析子进程的进度行、`--self-test`、环境自检；
* `packaging/launcher.py` 在导入 PySide6 **之前**先把命令行交给 `genophe3d/cli.py`
  分派：`--version` / `--probe-env` / `--install-data` / `--help` 都不再碰 Qt，
  也不会碰上 Qt 的启动失败或退出清理；命令行模式跑完直接结束进程，免得退出阶段的
  Qt / OpenMP 清理把一条命令拖成超时（`GENOPHE3D_NO_FAST_EXIT=1` 可关掉）；
* `packaging/spec/windows.spec` 打开 `disable_windowed_traceback=True`：漏出来的异常
  由 launcher 自己写进 stderr 并以非零码退出（要给人看的提示由它用 `MessageBoxW` 弹，
  `CI=true` 时不弹，`GENOPHE3D_NO_DIALOG=1` 也能关掉）；
* `packaging/verify_bundle.py` 改成**边跑边回显**子进程输出（卡住时日志里也有线索），
  超时后连子孙进程一起结束，并把子进程最后的输出一起打出来（同时写进
  `build/verify/install-data.log`，失败时随 `<artifact>-logs` 上传）。
  `--install-data` 的上限是 600 秒（只复制 150 MB 上下的母本），不再等满 1800 秒。

以后再遇到卡住，先看日志最后一行：写着「复制：builtin/models/xxx.pt」就是卡在复制，
只有一句 traceback 就是程序自己的异常（新版本一定会打出来），而不是数据本身。

**macOS CI 卡在「界面离屏自检」（第 4 步超时，日志里只有一行 Qt 字体提示）**
根因是 `--probe-env` 后面带的模块名没有被转发。界面按组探测依赖
（`env_check.PROBE_GROUPS`：基础库 / PyTorch 系 / TensorFlow 系），**每个子进程只加载
一类框架**；名字一丢，每个子进程都会把 torch 与 TensorFlow 一起加载 —— 这正是文档里
macOS 上 OpenMP / 共享内存冲突的来源，探测子进程会卡住，于是自检按「默认 → 单线程 →
原样 → 最小环境 → shell」一轮轮重试（最多 4 轮 × 120 秒 × 3 组），表现就是「一声不响
地卡到超时」。2026-09-21 合并命令行分派表时丢过一次，现在三处一起兜住：

* `genophe3d/cli.py` 转发模块名，`tools/ci_check.py env` 增加一条断言
  （`--probe-env numpy pandas` 必须只返回这两个模块）把这个契约钉住；
* 标准流改成**行缓冲**（`runtime.ensure_std_streams`）：冻结的程序写管道默认块缓冲，
  进程被超时杀掉时缓冲区里的进度会全部丢掉 —— 日志上只剩一个「超时」；
* `--self-test` 加了 **240 秒看门狗**（`genophe3d/app.py`）：任何一步卡住（没人能点的
  对话框、Qt 清理死锁、探测子进程冲突）都会打印一行并强制退出（退出码 2），
  不会再干等满 30 分钟。

**冻结后的程序一启动就报 `ModuleNotFoundError: No module named 'backports'`**
setuptools 78–80 的 `pkg_resources` 会以顶层名字导入 vendored 的 `jaraco.*` 与
`backports.tarfile`，而 PyInstaller 的静态分析收不全 `backports`，于是冻结后的程序
在 `pyi_rth_pkgres` 运行时钩子里直接崩掉（症状是「打包成功、程序一启动就报错」，
2026-09-20 的 macOS / Linux CI 就是这样失败的）。现在分两层处理：

* `requirements-build.txt` / `environment.yml` 把 setuptools 固定为 **84.0.0**
  —— 从 81 起 setuptools 不再提供 `pkg_resources`，PyInstaller 也就不会挂那个运行时钩子；
* `packaging/spec/_common.py` 的 `EXCLUDES` 里再显式排除 `pkg_resources` 兜底；
  PyInstaller 只有在 `pkg_resources` 进入依赖图时才会挂 `pyi_rth_pkgres`
  （见 `PyInstaller/hooks/rthooks.dat`），排除后构建日志里它出现 0 次。

  `tools/ci_check.py env` 会打印构建环境里能不能导入它，但**只提示、不拦构建**：
  Runner 镜像（尤其是 macOS 的 `/Users/runner/Library/...` 用户级 site-packages）
  常留着旧 setuptools 的残留副本，能 import 到并不代表打包会出问题，
  真正起保护作用的是 spec 里的排除项。

注意：`backports` / `jaraco` 只有在 import 过 setuptools 之后才可解析，
所以「按需补 hidden imports」并不可靠（试过，CI 上仍然会崩），不要走那条路。

**日志里的 `Node 20 is being deprecated` / `punycode` DeprecationWarning**
前者只是提示：部分 Action 仍声明 Node 20，Runner 已改为用 Node 24 运行它。
本工作流里的 Action 都已升到 Node 24 版本（`checkout@v7`、`setup-python@v7`、
`upload-artifact@v7`、`download-artifact@v8`、`action-gh-release@v3`），
不会再出现这条提示。
后者的 `DeprecationWarning` 来自 Node 运行时内部（Action 自身），属于提示信息，
不影响构建结果。

**Windows 构建报「没有找到 Inno Setup 6 的 ISCC.exe」**
装一个即可：`choco install innosetup -y`（或 `winget install -e --id JRSoftware.InnoSetup`）；
也可以用 `GENOPHE3D_ISCC` 指定 `ISCC.exe` 路径，或加 `--skip-installer`
只生成绿色版目录 + 便携 zip。CI 里默认带 `--require-installer`（`CI=true` 时也强制），
保证 Release 上不会少了安装包。

**打包后点「开始运行」提示无法启动进程**
说明子进程没有走 `--run-pipeline` 分支。检查 `genophe3d/core/runtime.py` 是否被正确打包，
以及 `JobRunner._start_current` 里是否误把 argv[0] 替换成了外部解释器。

**缺少 `ultralytics/cfg` 或 YOLO 报 `default.yaml` 找不到**
spec 中用 `collect_data_files("ultralytics")` 收集配置（`collect_all` 会把 `.py`
再复制一份当数据文件，白白多出上百 MB）；若自行裁剪 spec，请保留这部分。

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
