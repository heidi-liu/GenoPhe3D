#!/usr/bin/env bash
# Linux / 通用启动脚本
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${HERE}/.." && pwd)"
cd "${ROOT}"

PYTHON_BIN="${GENOPHE3D_PYTHON:-$(command -v python3)}"
exec "${PYTHON_BIN}" -m genophe3d "$@"
