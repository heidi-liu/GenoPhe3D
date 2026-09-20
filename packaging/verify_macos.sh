#!/usr/bin/env bash
# 验证已构建的 macOS 产物是否可用（构建后自检，也可用于发布前回归）。
#
#   packaging/verify_macos.sh [dist/GenoPhe3D.app]
#
# 检查六项：
#   1. 版本号可读；
#   2. 打包内的分析环境完整（torch / tensorflow / ultralytics / shap …）；
#   3. 内置数据与示例数据能安装到数据目录（等价于安装时的 --install-data）；
#   4. 分析子进程通道可用（用 Step 2 做真实计算并检查输出文件）；
#   5. TensorFlow/Keras 通道可用（用 Step 3 训练 1 个子模型 1 轮并检查预测文件）；
#   6. 图形界面可离屏构建、首页与四步页面可渲染（--self-test）。
#
# 全部检查都在临时目录里进行，不会写入用户的配置或数据目录。
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

APP="${1:-dist/GenoPhe3D.app}"
BIN="$APP/Contents/MacOS/GenoPhe3D"
PYTHON="${GENOPHE3D_PYTHON:-python3}"

[[ -x "$BIN" ]] || { echo "没有找到构建产物：$BIN" >&2; exit 1; }

WORK="${GENOPHE3D_VERIFY_DIR:-$(mktemp -d)}"
mkdir -p "$WORK"
export GENOPHE3D_HOME="$WORK/config"
export GENOPHE3D_WORKSPACE="$WORK/workspace"
export GENOPHE3D_DATA_HOME="$WORK/GenoPhe3D-Data"
echo "==> 验证目录：$WORK"
echo "    应用体积：$(du -sh "$APP" | cut -f1)"

echo "==> 1/6 版本"
"$BIN" --version

echo "==> 2/6 运行环境"
REPORT="$("$BIN" --probe-env 2>/dev/null | grep -E '^\{' | tail -1)"
"$PYTHON" - "$REPORT" <<'PY'
import json
import sys

payload = json.loads(sys.argv[1])
missing = [name for name, info in payload["modules"].items() if not info.get("ok")]
print(f"    Python {payload['python_version']} · frozen={payload['frozen']}")
for name, info in sorted(payload["modules"].items()):
    print(f"    - {name}: {info.get('version') or info.get('error', '缺失')}")
if missing:
    raise SystemExit("缺少依赖：" + "、".join(missing))
PY

echo "==> 3/6 内置数据与示例数据安装"
"$BIN" --install-data
BUILTIN="$GENOPHE3D_DATA_HOME/builtin"
DEMO="$GENOPHE3D_DATA_HOME/demo/step1_images"
for required in \
  "$BUILTIN/models/threeparts_best.pt" \
  "$BUILTIN/models/patterns_best.pt" \
  "$BUILTIN/color_calibration/color_card.txt" \
  "$BUILTIN/color_calibration/real_sorted.txt" \
  "$BUILTIN/color_calibration/region_data_reference.csv" \
  "$BUILTIN/step3/train_genotype_transposed_top2000.txt" \
  "$BUILTIN/step3/models/MTRN_model_1.h5" \
  "$BUILTIN/step4/gwas.assoc.txt" \
  "$GENOPHE3D_DATA_HOME/README.txt"; do
  [[ -s "$required" ]] || { echo "缺少内置数据：$required" >&2; exit 1; }
done
IMAGE_COUNT="$(find "$DEMO" -name '*.png' | wc -l | tr -d ' ')"
[[ "$IMAGE_COUNT" -ge 20 ]] || { echo "示例照片不足：$IMAGE_COUNT" >&2; exit 1; }
echo "    内置数据齐全，示例照片 $IMAGE_COUNT 张"

echo "==> 4/6 分析子进程通道（Step 2 颜色校正，用安装好的内置数据）"
OUT="$WORK/pred_calibrated.tsv"
"$BIN" --run-pipeline genophe3d.pipeline.color_calibration \
  --all "$BUILTIN/color_calibration/region_data_reference.csv" \
  --real "$BUILTIN/color_calibration/real_sorted.txt" \
  --color-card "$BUILTIN/color_calibration/color_card.txt" \
  --out "$OUT" > "$WORK/step2.log" 2>&1 || { tail -20 "$WORK/step2.log"; exit 1; }
grep -q '@@GENOPHE3D' "$WORK/step2.log" || { echo "没有收到协议行" >&2; exit 1; }
[[ -s "$OUT" ]] || { echo "没有生成 $OUT" >&2; exit 1; }
echo "    协议行与结果文件均正常：$OUT"

echo "==> 5/6 TensorFlow/Keras 通道（Step 3 表型预测）"
STEP3_OUT="$WORK/step3"
mkdir -p "$STEP3_OUT"
"$BIN" --run-pipeline genophe3d.pipeline.mtrn_resnet \
  --mode predict \
  --ref_snp "$BUILTIN/step3/train_genotype_transposed_top2000.txt" \
  --ref_phe "$BUILTIN/step3/new_train_lab_phe.txt" \
  --cand_snp "$BUILTIN/step3/test_genotype_transposed_top2000.txt" \
  --output "$STEP3_OUT" \
  --n_models 1 --epochs 1 --batch_size 64 > "$WORK/step3.log" 2>&1 \
  || { tail -20 "$WORK/step3.log"; exit 1; }
PRED="$STEP3_OUT/test_genotype_transposed_top2000.pred_lab.txt"
grep -q '@@GENOPHE3D' "$WORK/step3.log" || { echo "没有收到协议行" >&2; exit 1; }
[[ -s "$PRED" ]] || { echo "没有生成 $PRED" >&2; exit 1; }
echo "    预测结果正常：$PRED"

echo "==> 6/6 图形界面（首页 + 四步页面）"
"$BIN" --self-test "$WORK/ui" 2>&1 | tail -8

echo
echo "验证通过 ✔"
