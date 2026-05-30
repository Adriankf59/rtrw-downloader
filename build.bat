@echo off
title RTR Online Downloader - Build

echo.
echo ============================================================
echo   RTR Online Downloader - Build Script
echo   Pipeline: app.py -^> PyInstaller -^> dist/
echo ============================================================
echo.

:: Cek Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python tidak ditemukan. Install Python 3.10+ dari python.org
    pause
    exit /b 1
)

:: Step 1: Install dependencies
echo [1/4] Menginstall PyInstaller dan Pillow...
python -m pip install pyinstaller pillow PyQt5 --quiet --upgrade
if errorlevel 1 (
    echo [ERROR] Gagal install PyInstaller / Pillow.
    pause
    exit /b 1
)
echo       OK.
echo.

:: Step 2: Buat app.ico
echo [2/4] Membuat icon aplikasi (app.ico)...
python make_icon.py
if errorlevel 1 (
    echo [WARN] Gagal buat icon - PyInstaller tetap akan berjalan tanpa icon.
)
echo.

:: Step 3: PyInstaller
echo [3/4] Menjalankan PyInstaller (bisa memakan waktu 2-5 menit)...
echo.
python -m PyInstaller app.spec --clean --noconfirm
if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller gagal. Periksa pesan error di atas.
    pause
    exit /b 1
)

echo.
echo [4/4] Build selesai!
echo.
echo ============================================================
echo   Output: dist\RTR_Online_Downloader\
echo.
echo   Langkah selanjutnya - buat installer .exe:
echo   1. Install Inno Setup (jika belum):
echo      https://jrsoftware.org/isdl.php
echo   2. Buka installer.iss dengan Inno Setup
echo   3. Klik Build -^> Compile  (Ctrl+F9)
echo   4. Installer: Output\RTR_Online_Downloader_Setup.exe
echo ============================================================
echo.

:: Cari ISCC.exe — pakai variabel terpisah untuk path dengan (x86)
set "ISCC="
set "ISCC6X86=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
set "ISCC6=C:\Program Files\Inno Setup 6\ISCC.exe"
set "ISCC5X86=C:\Program Files (x86)\Inno Setup 5\ISCC.exe"

if exist "%ISCC6X86%" set "ISCC=%ISCC6X86%"
if exist "%ISCC6%"    set "ISCC=%ISCC6%"
if exist "%ISCC5X86%" set "ISCC=%ISCC5X86%"

if "%ISCC%"=="" (
    echo Inno Setup belum terinstall. Download dari: https://jrsoftware.org/isdl.php
    echo Setelah install, buka installer.iss dan klik Compile.
    goto :end
)

echo Inno Setup ditemukan: %ISCC%
set /p RUN_ISS="Compile installer.iss sekarang? [y/n]: "
if /i "%RUN_ISS%"=="y" (
    echo.
    echo Mengcompile installer...
    "%ISCC%" installer.iss
    if errorlevel 1 (
        echo [ERROR] Inno Setup gagal compile.
    ) else (
        echo.
        echo Installer berhasil: Output\RTR_Online_Downloader_Setup.exe
    )
)

:end
echo.
pause
