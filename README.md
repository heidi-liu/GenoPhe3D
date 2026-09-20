# GenoPhe3D

基因型 × 表型三维颜色分析平台 —— MTRN-iPP 四步流程的桌面端实现（macOS / Windows / Linux）。

1. **图像分割与初步颜色提取**：YOLO 三部位分割 + 斑纹分割
2. **颜色校正**：色卡 + 足底实测 Lab → CIE L\*a\*b\* 表型
3. **颜色表型预测**：Multi-ResNet（Bagging 集成）
4. **模型解释与 GWAS 可视化**：Kernel SHAP

## 普通用户（已打包版本）

- **安装**：见 `docs/安装说明.txt`。macOS 把 `GenoPhe3D.app` 拖进「应用程序」；
  Windows 运行 `setup.exe`；Linux 解压后执行 `./GenoPhe3D/install.sh`。
- **环境**：无需安装 Python / conda，程序自带分析环境与 YOLO 分割权重。
- **数据**：内置数据与示例照片在安装目录下的 `GenoPhe3D-Data` 里，可以直接修改；
  卸载 = 删除安装目录（项目文件夹在用户主目录下，不受影响）。

## 从源码运行

```bash
conda env create -f environment.yml     # 或者：pip install -r requirements-build.txt
conda activate genophe3d
python start_genophe3d.py
```

也可以直接双击 `launch/` 里的启动脚本（macOS 用 `.command`、Windows 用 `.bat`、Linux 用 `.sh`）。
只改界面时装 `requirements-gui.txt` 就够了（运行分析步骤会提示缺少依赖，属预期行为）。

## 打包成安装程序

```bash
packaging/build_macos.sh        # macOS → dist/GenoPhe3D-<版本>-macOS.dmg
packaging\build_windows.bat     # Windows → dist\GenoPhe3D-<版本>-win64-setup.exe + 便携 zip
packaging/build_linux.sh        # Linux → dist/GenoPhe3D-<版本>-linux-<架构>.tar.gz
```

PyInstaller 不能跨平台打包，所以每个平台都要在本平台构建。CI
（`.github/workflows/build-desktop.yml`：一个工作流、三个平台各一个 job）一次出齐
三套安装包：配置与仓库自检 → 装固定版本依赖 → 环境自检 → 构建 → 逐个核对产物 →
运行产物自检（版本 / 打包内依赖 / 内置数据 / 界面离屏渲染）→ 上传；打 tag 时三个
平台都成功后自动挂到 GitHub Release。也可以手动只构建某一个平台，方便单独调试。

打包、签名、公证与常见问题见 `docs/BUILD.md`。

## 目录结构

| 路径 | 说明 |
| --- | --- |
| `genophe3d/` | 应用源码：`core/` 配置与进程调度、`pipeline/` 四步分析、`ui/` PySide6 界面、`resources/` 图标与内置资源 |
| `data/` | 打包母本：模型权重、色卡、参考数据、示例照片（由 `tools/gather_payload.py` 汇集） |
| `packaging/` | 打包脚本、PyInstaller 配置（`spec/` 下 macOS / Windows / Linux 各一份，共用 `_common.py`）、Inno Setup 脚本、产物自检脚本 |
| `tools/` | 开发辅助脚本：母本汇集、i18n 词条检查、界面截图、仓库体检、CI 前置自检 |
| `launch/` | 源码运行的启动器（双击即可，Windows / macOS / Linux 各一份） |
| `docs/` | `BUILD.md`（打包文档）、`安装说明.txt`（随安装包分发） |
| `MTRN-iPP.md` | 分析方法的详细文档与原始步骤说明 |
| `5picture/` | 图件绘制脚本（`MTRN-iPP.md` 引用） |

`environment.yml` 与 `requirements-build.txt` 的版本必须保持一致：前者用于本地 conda
环境，后者是 CI 与打包的唯一依赖清单。

## 仓库约定（什么入库、什么不入库）

- **入库**：`genophe3d/` 源码、`packaging/` 打包脚本与配置、`tools/`、`launch/`、
  `docs/`、`.github/`、依赖清单，以及**安装包母本** `data/`（模型权重、色卡、参考数据、
  示例照片 —— 远程打包必须要它们）。
- **不入库**：`build/`、`dist/`、安装包产物（`*.dmg` / `*.exe` / `*.zip` / `*.tar.gz` …）、
  缓存（`__pycache__/`、`.DS_Store`）、实验中间结果（`*.npy`，以及 `data/builtin` 之外的
  `*.pt` / `*.h5`）、四个原始分析目录 `step1…step4/`、`RefUI/`。
- 当前跟踪 188 个文件、约 153 MB，其中约 150 MB 是必须随安装包分发的母本数据。

`tools/check_repo_hygiene.py` 会检查这套约定（核心文件是否都在库里、有没有把大文件或
产物提交进来、忽略规则是否覆盖到位），CI 每次构建前都会先跑一遍。
