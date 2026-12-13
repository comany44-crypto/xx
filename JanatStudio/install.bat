@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto deps
py -3.12 -m venv .venv >nul 2>&1 && goto deps
set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"
if exist "%PY%" goto venv
echo Python 3.12 is missing. Installing it now...
winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements
if not exist "%PY%" goto nopython
:venv
"%PY%" -m venv .venv || goto err
:deps
.venv\Scripts\python -m pip install PySide6 pillow requests arabic-reshaper python-bidi imageio-ffmpeg edge-tts qrcode python-docx openpyxl "rembg[cpu]" || goto err
.venv\Scripts\python -c "from PIL import Image; Image.open('logos/company.jpg').save('icon.ico')"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\JanatStudio.lnk');$s.TargetPath='%cd%\.venv\Scripts\pythonw.exe';$s.Arguments='ui.py';$s.WorkingDirectory='%cd%';$s.IconLocation='%cd%\icon.ico';$s.Save()"
echo Done. Open JanatStudio from the desktop.
pause
exit /b
:nopython
echo.
echo Could not install Python automatically.
echo Download and run: https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe
echo Tick "Add python.exe to PATH", then run install.bat again.
pause
exit /b 1
:err
echo.
echo Installation failed. Take a photo of the lines above.
pause
exit /b 1
