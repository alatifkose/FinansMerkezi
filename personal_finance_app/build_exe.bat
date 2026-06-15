@echo off
setlocal

cd /d "%~dp0"

echo ========================================
echo  Kisisel Finans Merkezi - EXE Build
echo ========================================
echo.

echo [1/3] Eski build ve dist klasorleri temizleniyor...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
echo.

echo [2/3] PyInstaller ile EXE olusturuluyor...
pyinstaller --noconfirm --windowed --name "KisiselFinansMerkezi" main.py
if errorlevel 1 (
    echo.
    echo BUILD BASARISIZ!
    exit /b 1
)
echo.

echo [3/3] Build tamamlandi.
echo.
echo Calistirmak icin:
echo   dist\KisiselFinansMerkezi\KisiselFinansMerkezi.exe
echo.
echo Veritabani konumu (silinmez, korunur):
echo   %LOCALAPPDATA%\KisiselFinansMerkezi\finance.db
echo.

endlocal
