@echo off
rem Windows 启动脚本：双击即可运行
setlocal

set "HERE=%~dp0"
cd /d "%HERE%.."

set "PYTHON_BIN=%GENOPHE3D_PYTHON%"
if "%PYTHON_BIN%"=="" (
  if exist "%USERPROFILE%\miniconda3\envs\genophe3d\python.exe" (
    set "PYTHON_BIN=%USERPROFILE%\miniconda3\envs\genophe3d\python.exe"
  ) else (
    set "PYTHON_BIN=python"
  )
)

"%PYTHON_BIN%" -m genophe3d %*
if errorlevel 1 (
  echo.
  echo 启动失败，请检查 conda 环境 genophe3d 是否已安装 PySide6。
  pause
)
endlocal
