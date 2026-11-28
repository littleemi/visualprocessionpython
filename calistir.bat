@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0"

set "PYTHON_EXE=%~dp0venv\Scripts\python.exe"

if not exist "%PYTHON_EXE%" (
    echo [HATA] Sanal ortam bulunamadi: %PYTHON_EXE%
    echo Once asagidaki komutlarla kurulum yapin:
    echo   python -m venv venv
    echo   venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

echo ==================================================
echo [1/2] Birim testleri calistiriliyor...
echo ==================================================
"%PYTHON_EXE%" -m unittest discover -s tests -v
if errorlevel 1 (
    echo.
    echo [HATA] Testler basarisiz oldu. Uygulama baslatilmadi.
    pause
    exit /b 1
)

if /i "%~1"=="test" (
    echo.
    echo [OK] Tum testler basariyla gecti.
    exit /b 0
)

echo.
echo ==================================================
echo [2/2] Kamera uygulamasi baslatiliyor...
echo Duraklat/Devam: 'p'  ^|  Cikis: 'q'
echo ==================================================
"%PYTHON_EXE%" -m src.kamera
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [HATA] Uygulama hata kodu ile kapandi: %EXIT_CODE%
    pause
    exit /b %EXIT_CODE%
)

echo.
echo Uygulama kapatildi.
pause
exit /b 0
