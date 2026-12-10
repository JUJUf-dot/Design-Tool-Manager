@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3 -m pip install --upgrade pyinstaller
if errorlevel 1 goto fail
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name "DesignToolManager" DesignToolManager.py
if errorlevel 1 goto fail
if not exist "dist\data" mkdir "dist\data"
if not exist "dist\plugins" mkdir "dist\plugins"
if exist "data\*" xcopy "data\*" "dist\data\" /E /I /Y >nul
if exist "plugins\*" xcopy "plugins\*" "dist\plugins\" /E /I /Y >nul
echo.
echo EXE 已建立：dist\DesignToolManager.exe
echo 請連同 dist 資料夾內的 data、plugins 一起使用。
pause
exit /b 0
:fail
echo 建置失敗，請確認 Python 3 與網路連線。
pause
exit /b 1
