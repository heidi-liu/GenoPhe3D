name: Build desktop packages

# 触发方式：
#   * 手动运行（Actions → Build desktop packages → Run workflow）
#   * 打 tag（v1.0.0 之类）时自动构建并把安装包挂到 Release
#
# 三个平台各自在本机打包（PyInstaller 不能跨平台），构建脚本与本地完全一致：
#   macOS  → packaging/build_macos.sh
#   Windows→ packaging/build_windows.py（批处理只做薄封装）
#   Linux  → packaging/build_linux.sh
# 构建完成后先自检产物（版本、打包内环境、内置数据、界面离屏渲染），
# 再上传 artifact，最后（仅打 tag 时）挂到 Release。
on:
  workflow_dispatch:
  push:
    tags:
      - "v*"

permissions:
  contents: read

# 同一个分支/tag 只保留一次构建，避免重复的 Runner 与 Release 竞争
concurrency:
  group: build-desktop-${{ github.ref }}
  cancel-in-progress: true

env:
  # 需要临时放宽产物自检（例如受限环境里 OpenMP/共享内存误报）时改成 --lax
  GENOPHE3D_VERIFY_ARGS: ""
  PYTHONIOENCODING: utf-8

jobs:
  build:
    name: ${{ matrix.name }}
    runs-on: ${{ matrix.os }}
    timeout-minutes: 180
    permissions:
      # 打 tag 时 softprops/action-gh-release 需要写权限，其余情况只读
      contents: write
    strategy:
      fail-fast: false
      matrix:
        include:
          - name: macOS (arm64)
            os: macos-15
            python: "3.10"
            artifact: GenoPhe3D-macOS
            command: bash packaging/build_macos.sh
            executable: dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D
            output: dist/GenoPhe3D-*-macOS.dmg
            release-files: dist/GenoPhe3D-*-macOS.dmg
          - name: Windows x64
            os: windows-2025
            python: "3.10"
            artifact: GenoPhe3D-Windows
            command: python packaging/build_windows.py --require-installer
            executable: dist/GenoPhe3D/GenoPhe3D.exe
            output: |
              dist/GenoPhe3D-*-win64-setup.exe
              dist/GenoPhe3D-*-win64-portable.zip
            release-files: |
              dist/GenoPhe3D-*-win64-setup.exe
              dist/GenoPhe3D-*-win64-portable.zip
          - name: Linux x86_64
            # 22.04 的 glibc 更老，产出的 tar.gz 能在更多发行版上直接运行；
            # 换成 ubuntu-24.04 会抬高最低 glibc 要求，非必要不要动。
            os: ubuntu-22.04
            python: "3.10"
            artifact: GenoPhe3D-Linux
            command: bash packaging/build_linux.sh
            executable: dist/GenoPhe3D/GenoPhe3D
            output: dist/GenoPhe3D-*-linux-*.tar.gz
            release-files: dist/GenoPhe3D-*-linux-*.tar.gz

    steps:
      - name: 检出代码
        uses: actions/checkout@v5

      - name: 安装 Python ${{ matrix.python }}
        uses: actions/setup-python@v6
        with:
          python-version: ${{ matrix.python }}
          cache: pip
          cache-dependency-path: requirements-build.txt

      - name: 释放磁盘空间（Linux）
        if: runner.os == 'Linux'
        shell: bash
        run: |
          # 删掉运行器里用不到的大块预装工具，为安装依赖（TensorFlow 等）留出空间。
          sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc \
                      /opt/hostedtoolcache/CodeQL /usr/local/share/boost
          sudo apt-get clean
          echo "释放后磁盘余量："
          df -h /

      - name: 安装依赖
        shell: bash
        run: |
          python -m pip install --upgrade pip
          # Linux/Windows 先装 CPU 版 torch：默认的 torch 会拖进约 2.5GB 的 NVIDIA
          # CUDA 运行库，既撑爆磁盘、又让安装包臃肿。macOS 的 torch 本来就没有 CUDA，
          # 这样三个平台也保持一致。（分析本身在 CPU 上即可运行。）
          if [ "${{ runner.os }}" != "macOS" ]; then
            python -m pip install "torch==2.6.0+cpu" "torchvision==0.21.0+cpu" \
              --extra-index-url https://download.pytorch.org/whl/cpu
          fi
          python -m pip install -r requirements-build.txt
          python - <<'PY'
          import sys
          import torch
          print("torch", torch.__version__, "| CUDA:", torch.version.cuda)
          if torch.version.cuda:
              sys.exit("检测到 CUDA 版 torch（应为 CPU 版）：会显著撑大安装包并占满磁盘")
          PY

      - name: 安装 Linux 系统依赖（Qt 运行库，PySide6 离屏渲染需要）
        if: runner.os == 'Linux'
        shell: bash
        run: |
          sudo apt-get update
          sudo apt-get install -y \
            libegl1 libgl1 libglib2.0-0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 \
            libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 \
            libxcb-cursor0 libdbus-1-3 libfontconfig1 libfreetype6 patchelf

      - name: 安装 Inno Setup（Windows 安装包编译器）
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          choco install innosetup -y --no-progress
          # 立刻确认 ISCC.exe 可用，并把它交给构建脚本：
          # 找不到就在这里失败，而不是等到 upload-artifact 才发现没有 setup.exe。
          $candidates = @(
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
          )
          $iscc = Get-ChildItem -Path $candidates -ErrorAction SilentlyContinue | Select-Object -First 1
          if (-not $iscc) { throw "没有找到 Inno Setup 的 ISCC.exe（choco install innosetup 是否成功？）" }
          Write-Host "ISCC: $($iscc.FullName)"
          "GENOPHE3D_ISCC=$($iscc.FullName)" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8

      - name: 环境自检（确认依赖齐全）
        shell: bash
        run: |
          python - <<'PY'
          import importlib
          for name in ("PySide6.QtWidgets", "PySide6.QtSvg", "torch", "tensorflow",
                       "keras", "ultralytics", "shap", "sklearn", "cv2", "numpy",
                       "pandas", "matplotlib", "h5py"):
              importlib.import_module(name)
              print("ok", name)
          PY

      - name: 构建安装包
        shell: bash
        run: |
          # macOS / Linux 的构建脚本用 GENOPHE3D_PYTHON 指定解释器；
          # Windows 走 packaging/build_windows.py，直接用当前解释器（setup-python 装的），
          # 不用经 cmd.exe，也就绕开了批处理解析与换行符的一堆坑。
          if [ "${{ runner.os }}" != "Windows" ]; then
            export GENOPHE3D_PYTHON="$(python -c 'import sys; print(sys.executable)')"
            echo "使用解释器：$GENOPHE3D_PYTHON"
          fi
          ${{ matrix.command }}

      - name: 构建产物清单（诊断）
        if: always()
        shell: bash
        run: |
          echo "=== dist/ 顶层 ==="
          ls -la dist 2>/dev/null || echo "（没有 dist 目录）"
          echo "=== 构建日志末尾 ==="
          for file in build/logs/*.log; do
            [ -f "$file" ] || continue
            echo "--- $file ---"
            tail -40 "$file"
          done

      - name: 校验产物齐全（缺文件立刻报错）
        shell: bash
        run: |
          missing=0
          while IFS= read -r pattern; do
            pattern="$(printf '%s' "$pattern" | tr -d '\r' | xargs)"
            [ -n "$pattern" ] || continue
            matched=0
            for file in $pattern; do
              [ -e "$file" ] || continue
              matched=1
              printf '  产物：%s  %s\n' "$(du -h "$file" | cut -f1)" "$file"
            done
            if [ "$matched" -eq 0 ]; then
              echo "缺少产物：$pattern" >&2
              missing=1
            fi
          done <<< "${{ matrix.output }}"
          exit $missing

      - name: 运行产物自检（版本 / 打包内环境 / 内置数据 / 界面）
        shell: bash
        run: |
          python packaging/verify_bundle.py "${{ matrix.executable }}" \
            --work build/verify ${{ env.GENOPHE3D_VERIFY_ARGS }}

      - name: 上传构建产物
        uses: actions/upload-artifact@v7
        with:
          name: ${{ matrix.artifact }}
          path: ${{ matrix.output }}
          if-no-files-found: error
          # 安装包/镜像/归档本身已是压缩格式，再压一遍只会白白耗费时间
          compression-level: 0
          overwrite: true

      - name: 上传构建日志（失败时便于定位）
        if: failure()
        uses: actions/upload-artifact@v7
        with:
          name: ${{ matrix.artifact }}-logs
          path: build/logs
          if-no-files-found: ignore
          retention-days: 7
          overwrite: true

      - name: 上传到 Release（仅打 tag 时）
        if: startsWith(github.ref, 'refs/tags/')
        uses: softprops/action-gh-release@v3
        with:
          files: ${{ matrix.release-files }}
          fail_on_unmatched_files: true