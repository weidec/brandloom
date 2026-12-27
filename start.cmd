@echo off
setlocal
cd /d "%~dp0"

rem BrandLoom needs Python 3.10+ and nothing else.
where py >nul 2>nul
if not errorlevel 1 goto use_py
where python >nul 2>nul
if not errorlevel 1 goto use_python

echo.
echo BrandLoom 需要 Python 3.10 或更高版本。
echo 请先安装 Python，并勾选 "Add Python to PATH"，然后重新双击 start.cmd。
echo.
pause
exit /b 1

:use_py
py -3 -m brandloom --open %*
goto done

:use_python
python -m brandloom --open %*
goto done

:done
if errorlevel 1 (
  echo.
  echo BrandLoom 启动失败。请确认已安装 Python 3.10+，或尝试：python -m brandloom --port 8766
  echo.
  pause
  exit /b 1
)
exit /b 0
