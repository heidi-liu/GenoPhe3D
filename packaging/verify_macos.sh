#!/usr/bin/env bash
# 验证已构建的 macOS 产物是否可用（构建后自检，也可用于发布前回归）。
#
#   packaging/verify_macos.sh [dist/GenoPhe3D.app] [额外参数…]
#
# 检查项见 packaging/verify_bundle.py（三平台通用）：
#   1. 版本号可读；
#   2. 打包内的分析环境完整（torch / tensorflow / ultralytics / shap …）；
#   3. 内置数据与示例数据能安装到数据目录（等价于安装时的 --install-data）；
#   4. 图形界面可离屏构建、首页与四步页面、设置与关于都能打开（--self-test）；
#   5. 分析子进程通道可用（Step 2 真实计算、Step 3 训练 1 个子模型 1 轮）。
#
# 默认按 --full 跑完整回归；验证全程在临时目录里进行，不会写入用户的配置与数据目录。
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

APP="${1:-dist/GenoPhe3D.app}"
if [[ $# -gt 0 ]]; then
  shift
fi

BIN="$APP/Contents/MacOS/GenoPhe3D"
[[ -x "$BIN" ]] || { echo "没有找到构建产物：$BIN" >&2; exit 1; }

PYTHON="${GENOPHE3D_PYTHON:-python3}"
exec "$PYTHON" packaging/verify_bundle.py "$BIN" --full "$@"
