#!/bin/bash
# macOS 双击启动脚本（Finder 中可直接双击运行）
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${HERE}/.." && pwd)"
cd "${ROOT}"

PYTHON_BIN="${GENOPHE3D_PYTHON:-}"
if [ -z "${PYTHON_BIN}" ]; then
  for candidate in \
    "${HOME}/miniconda3/envs/genophe3d/bin/python" \
    "${HOME}/anaconda3/envs/genophe3d/bin/python" \
    "${HOME}/miniforge3/envs/genophe3d/bin/python" \
    "$(command -v python3 || true)"; do
    if [ -n "${candidate}" ] && [ -x "${candidate}" ]; then
      PYTHON_BIN="${candidate}"
      break
    fi
  done
fi

if [ -z "${PYTHON_BIN}" ]; then
  echo "未找到 Python 解释器，请设置 GENOPHE3D_PYTHON 环境变量指向 conda 环境中的 python。"
  read -r -p "按回车键退出…" _
  exit 1
fi

exec "${PYTHON_BIN}" -m genophe3d "$@"
