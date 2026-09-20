@echo off
rem 构建 Windows 可安装程序：dist\GenoPhe3D\GenoPhe3D.exe
rem 若已安装 Inno Setup，则进一步生成 dist\GenoPhe3D-<版本>-win64-setup.exe
rem
rem 用法：
rem   packaging\build_windows.bat
rem   set GENOPHE3D_PYTHON=C:\path\to\python.exe && packaging\build_windows.bat
setlocal enabledelayedexpansion

set "REPO=%~dp0.."
cd /d "%REPO%"

if "%GENOPHE3D_PYTHON%"=="" set "GENOPHE3D_PYTHON=python"
set "PYTHON=%GENOPHE3D_PYTHON%"
set "APP_NAME=GenoPhe3D"
set "PYINSTALLER_CONFIG_DIR=%CD%\build\pyinstaller-cache"

echo ==^> 检查构建环境：%PYTHON%
%PYTHON% -c "import PySide6, PyInstaller" || (echo 缺少构建依赖：pip install pyinstaller & exit /b 1)

for /f "delims=" %%v in ('%PYTHON% -c "import sys;sys.path.insert(0,'.');from genophe3d.branding import APP_VERSION;print(APP_VERSION)"') do set "VERSION=%%v"
echo ==^> GenoPhe3D %VERSION%

echo ==^> 生成应用图标
%PYTHON% packaging\make_icons.py || exit /b 1

echo ==^> PyInstaller 打包（首次构建可能需要数分钟）
%PYTHON% tools\gather_payload.py build\stage\payload || exit /b 1
%PYTHON% -m PyInstaller --noconfirm --clean --workpath build\pyinstaller --distpath dist packaging\GenoPhe3D.spec || exit /b 1

if not exist "dist\%APP_NAME%\%APP_NAME%.exe" (
  echo 构建失败：没有生成 dist\%APP_NAME%\%APP_NAME%.exe
  exit /b 1
)

echo ==^> 生成安装包
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
  "%ISCC%" /DMyAppVersion=%VERSION% packaging\installer_windows.iss || exit /b 1
  echo   已生成 dist\%APP_NAME%-%VERSION%-win64-setup.exe
) else (
  echo   [提示] 未检测到 Inno Setup 6，仅生成绿色版目录 dist\%APP_NAME%
  echo         安装 Inno Setup 后重新运行本脚本即可生成 setup.exe
)

echo.
echo 构建完成：dist\%APP_NAME%
endlocal
