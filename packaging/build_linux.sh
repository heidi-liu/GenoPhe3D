#!/usr/bin/env bash
# 构建 Linux 版本：dist/GenoPhe3D/GenoPhe3D + dist/GenoPhe3D-<版本>-linux-x86_64.tar.gz
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

PYTHON="${GENOPHE3D_PYTHON:-python3}"
APP_NAME="GenoPhe3D"
export PYINSTALLER_CONFIG_DIR="${PYINSTALLER_CONFIG_DIR:-$PWD/build/pyinstaller-cache}"

"$PYTHON" -c "import PySide6, PyInstaller" || {
  echo "缺少构建依赖：pip install pyinstaller" >&2
  exit 1
}
VERSION="$("$PYTHON" -c 'import sys; sys.path.insert(0, "."); from genophe3d.branding import APP_VERSION; print(APP_VERSION)')"

"$PYTHON" packaging/make_icons.py

echo "==> 汇集安装包母本（内置数据 + 示例照片）"
"$PYTHON" tools/gather_payload.py build/stage/payload

"$PYTHON" -m PyInstaller --noconfirm --clean \
  --workpath build/pyinstaller --distpath dist \
  packaging/GenoPhe3D.spec

ARCH="$(uname -m)"

echo "==> 精简动态库符号（只去掉本地符号，导出符号保持不变）"
find "dist/$APP_NAME" -type f -name "*.so*" -size +8M -print0 | xargs -0 -n1 strip -x 2>/dev/null || true

# 桌面入口与图标：解压后运行 install.sh 即可出现在应用菜单里
cat > "dist/$APP_NAME/GenoPhe3D.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=GenoPhe3D
Name[zh_CN]=GenoPhe3D 基因型×表型三维分析
Comment=Genotype × phenotype 3D colour analysis (MTRN-iPP)
Comment[zh_CN]=基因型 × 表型三维颜色分析（MTRN-iPP）
Exec=GenoPhe3D
Icon=GenoPhe3D
Terminal=false
Categories=Science;Biology;Education;
DESKTOP
if [[ -f build/assets/GenoPhe3D-256.png ]]; then
  cp -f build/assets/GenoPhe3D-256.png "dist/$APP_NAME/GenoPhe3D.png"
fi
cat > "dist/$APP_NAME/install.sh" <<'INSTALL'
#!/usr/bin/env bash
# 把 GenoPhe3D 安装到 ~/.local/GenoPhe3D 并登记桌面菜单项（无需 root）
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${GENOPHE3D_PREFIX:-$HOME/.local/GenoPhe3D}"
mkdir -p "$TARGET" "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons"
cp -a "$HERE/." "$TARGET/"
ln -sf "$TARGET/GenoPhe3D" "$HOME/.local/bin/GenoPhe3D"
sed "s|^Exec=.*|Exec=$TARGET/GenoPhe3D|; s|^Icon=.*|Icon=$HOME/.local/share/icons/GenoPhe3D.png|" \
  "$TARGET/GenoPhe3D.desktop" > "$HOME/.local/share/applications/GenoPhe3D.desktop"
if [[ -f "$TARGET/GenoPhe3D.png" ]]; then
  cp -f "$TARGET/GenoPhe3D.png" "$HOME/.local/share/icons/GenoPhe3D.png"
fi
echo "已安装到 $TARGET；程序菜单里会出现 GenoPhe3D（数据目录：$TARGET/GenoPhe3D-Data）。"
echo "卸载：删除 $TARGET 与 ~/.local/share/applications/GenoPhe3D.desktop 即可。"
INSTALL
chmod +x "dist/$APP_NAME/install.sh"

ARCHIVE="dist/${APP_NAME}-${VERSION}-linux-${ARCH}.tar.gz"
tar -C dist -czf "$ARCHIVE" "$APP_NAME"

echo "构建完成："
echo "  可执行文件：dist/$APP_NAME/$APP_NAME"
echo "  归档：$ARCHIVE"
echo "  安装：解压后运行 ./GenoPhe3D/install.sh（安装到 ~/.local/GenoPhe3D）"
