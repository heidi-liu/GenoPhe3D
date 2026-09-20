@echo off
rem GenoPhe3D Windows 构建入口（薄封装）。
rem
rem 真正的构建逻辑在 packaging\build_windows.py：cmd.exe 对换行符（CRLF/LF）、
rem for /f、延迟展开与代码页都很敏感，历史上出现过「脚本没有真正执行、
rem 但返回成功」的情况（CI 一路走到 upload-artifact 才发现 dist 里什么都没有）。
rem 放进 Python 之后每一步都会显式检查退出码与产物，失败立刻中断。
rem
rem 用法：
rem   packaging\build_windows.bat                     完整构建（含 Inno Setup 安装包）
rem   packaging\build_windows.bat --skip-installer    只做绿色版目录 + 便携 zip
rem   packaging\build_windows.bat --require-installer 找不到 Inno Setup 就报错
rem   set GENOPHE3D_PYTHON=C:\path\to\python.exe && packaging\build_windows.bat
setlocal

set "REPO=%~dp0.."
cd /d "%REPO%"
if "%GENOPHE3D_PYTHON%"=="" set "GENOPHE3D_PYTHON=python"

"%GENOPHE3D_PYTHON%" packaging\build_windows.py %*
set "CODE=%ERRORLEVEL%"

if not "%CODE%"=="0" echo [错误] 构建失败，退出码 %CODE%
exit /b %CODE%
