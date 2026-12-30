@echo off
setlocal
cd /d "%~dp0"
title NOVA CLICK - Build EXE
echo Building NOVA CLICK standalone Windows application...
where py >nul 2>nul
if errorlevel 1 goto no_python
py -3.11 -m pip install --use-feature=truststore -r requirements.txt "pyinstaller>=6.13,<7" pillow
if errorlevel 1 goto failed
py -3.11 make_icon.py
if errorlevel 1 goto failed
py -3.11 -m PyInstaller --noconfirm --clean --onefile --windowed --name "NOVA CLICK" --icon "nova_click.ico" --collect-all pynput --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 --hidden-import pynput._util.win32 main.py
if errorlevel 1 goto failed
copy /y "dist\NOVA CLICK.exe" ".\NOVA CLICK.exe" >nul
echo.
echo DONE: NOVA CLICK.exe
pause
exit /b 0
:no_python
echo Python 3.11 x64 is required only to build the EXE.
pause
exit /b 1
:failed
echo Build failed. Read the error above.
pause
exit /b 1
