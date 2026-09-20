#!/usr/bin/env bash
# 构建 macOS 可安装程序：dist/GenoPhe3D.app + dist/GenoPhe3D-<版本>-macOS.dmg
#
# 用法：
#   packaging/build_macos.sh                 # 使用 PATH 中的 python
#   GENOPHE3D_PYTHON=/path/to/python packaging/build_macos.sh
#   GENOPHE3D_SKIP_DMG=1 packaging/build_macos.sh    # 只要 dist/GenoPhe3D.app，不生成 DMG
#
# 前置条件：该 Python 环境已经安装 requirements-gui.txt 与 environment.yml 中的依赖，
# 并且已安装 PyInstaller（pip install pyinstaller）。
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

PYTHON="${GENOPHE3D_PYTHON:-python3}"
APP_NAME="GenoPhe3D"

# PyInstaller 默认把二进制缓存写在 ~/Library/Application Support；
# 改到项目内可以避免权限/沙箱问题，也方便清理。
export PYINSTALLER_CONFIG_DIR="${PYINSTALLER_CONFIG_DIR:-$PWD/build/pyinstaller-cache}"

echo "==> 检查构建环境：$PYTHON"
"$PYTHON" - <<'PY'
import sys
missing = []
for module in ("PySide6", "PyInstaller"):
    try:
        __import__(module)
    except ImportError:
        missing.append(module)
if missing:
    raise SystemExit("缺少构建依赖：" + "、".join(missing) + "（pip install pyinstaller）")
print(f"    Python {sys.version.split()[0]} · {sys.executable}")
PY

# 打包会直接重写 dist/GenoPhe3D.app：正在运行的实例随后再导入任何模块都可能报
# zlib.error 之类的归档错误（详见 docs/BUILD.md）。这里只提醒，不中断构建。
if command -v pgrep >/dev/null 2>&1 \
   && pgrep -f "Contents/MacOS/$APP_NAME" >/dev/null 2>&1; then
  echo "    [警告] 检测到正在运行的 $APP_NAME：本次构建会重写 dist/$APP_NAME.app，" >&2
  echo "            正在运行的实例之后可能报归档错误，建议先退出它再继续。" >&2
fi

VERSION="$("$PYTHON" -c 'import sys; sys.path.insert(0, "."); from genophe3d.branding import APP_VERSION; print(APP_VERSION)')"
echo "==> GenoPhe3D $VERSION"

echo "==> 生成应用图标"
"$PYTHON" packaging/make_icons.py

echo "==> 编译预检（语法错误会在这里直接暴露，而不是进包后才失败）"
"$PYTHON" -m compileall -q genophe3d tools start_genophe3d.py packaging/launcher.py \
  || { echo "源码存在语法错误，已中止构建" >&2; exit 1; }

echo "==> 配置自检（工作流与三份 spec 是否可解析）"
"$PYTHON" tools/ci_check.py configs

echo "==> 汇集安装包母本（内置数据 + 示例照片）"
"$PYTHON" tools/gather_payload.py build/stage/payload

# 上一轮构建如果被中断，dist 里的 .app 会留下半成品；--noconfirm 只负责覆盖
# COLLECT 的输出目录，不保证清掉 .app 里的陈旧文件，先清掉更稳妥。
echo "==> 清理上一轮产物（dist/${APP_NAME}.app）"
rm -rf "dist/$APP_NAME.app"

echo "==> PyInstaller 打包（首次构建可能需要数分钟）"
mkdir -p build/logs
LOG="build/logs/pyinstaller-$(date +%Y%m%d-%H%M%S).log"
"$PYTHON" -m PyInstaller --noconfirm --clean \
  --workpath build/pyinstaller --distpath dist \
  packaging/spec/macos.spec > "$LOG" 2>&1 || { tail -30 "$LOG"; exit 1; }
echo "    日志：$LOG"

APP="dist/$APP_NAME.app"
if [[ ! -d "$APP" ]]; then
  echo "构建失败：没有生成 $APP" >&2
  tail -30 "$LOG" >&2
  exit 1
fi
[[ -x "$APP/Contents/MacOS/$APP_NAME" ]] || { echo "构建失败：$APP 结构不完整" >&2; exit 1; }

echo "==> 精简动态库符号（约省 250 MB：只去掉本地符号，导出符号保持不变）"
find "$APP/Contents/Frameworks" -type f \( -name "*.dylib" -o -name "*.so" \) -size +8M -print0 \
  | xargs -0 -n1 strip -x 2>/dev/null || true

echo "==> 清理扩展属性并做临时签名（未签名程序在本机无法直接运行）"
xattr -cr "$APP" || true
if command -v codesign >/dev/null 2>&1; then
  codesign --force --deep --sign - "$APP" || echo "    [警告] 临时签名失败，可手动执行 codesign"
fi

echo "==> 运行打包后的程序自检：--version"
BIN="$APP/Contents/MacOS/$APP_NAME"
"$BIN" --version || { echo "构建失败：打好的程序无法启动（$BIN）" >&2; exit 1; }

if [[ "${GENOPHE3D_SKIP_DMG:-0}" == "1" ]]; then
  echo
  echo "已跳过 DMG（GENOPHE3D_SKIP_DMG=1）。"
  echo "构建完成："
  echo "  应用：$APP"
  echo "  体积：$(du -sh "$APP" | cut -f1)"
  exit 0
fi

echo "==> 生成 DMG 安装镜像"
DMG="dist/${APP_NAME}-${VERSION}-macOS.dmg"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
# ditto 能正确处理 app bundle 中的符号链接与扩展属性
ditto "$APP" "$STAGE/$APP_NAME.app"
ln -s /Applications "$STAGE/Applications"
cp docs/安装说明.txt "$STAGE/安装说明.txt"

if ! hdiutil create -volname "$APP_NAME" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null; then
  echo "    [警告] hdiutil 生成 DMG 失败（常见原因：需要在普通终端里执行，或缺少磁盘映像权限）。" >&2
  echo "            应用本身已生成：$APP" >&2
  echo "            可手动打包：hdiutil create -volname $APP_NAME -srcfolder \"$STAGE\" -ov -format UDZO \"$DMG\"" >&2
  trap - EXIT
  echo "            本次挂载目录保留在：$STAGE" >&2
  # GitHub Actions 上安装包就是 DMG，必须产出；本地构建允许只留 .app
  if [[ "${CI:-}" == "true" ]]; then
    echo "    CI 环境要求生成 DMG，构建失败。" >&2
    exit 1
  fi
  exit 0
fi

[[ -s "$DMG" ]] || { echo "构建失败：没有生成 $DMG" >&2; exit 1; }

echo
echo "构建完成，产物："
printf '  %9s  %s\n' "$(du -sh "$APP" | cut -f1)" "$APP"
printf '  %9s  %s\n' "$(du -sh "$DMG" | cut -f1)" "$DMG"
