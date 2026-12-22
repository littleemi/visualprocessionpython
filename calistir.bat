@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0"

set "PYTHON_EXE=%~dp0venv\Scripts\python.exe"
set "RUFF_EXE=%~dp0venv\Scripts\ruff.exe"

if not exist "%PYTHON_EXE%" (
    echo [HATA] Sanal ortam bulunamadi: %PYTHON_EXE%
    echo Once asagidaki komutlarla kurulum yapin:
    echo   python -m venv venv
    echo   venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
    pause
    exit /b 1
)

if /i "%~1"=="lint" (
    if not exist "%RUFF_EXE%" (
        echo [HATA] ruff kurulu degil. Kurmak icin:
        echo   venv\Scripts\pip install -r requirements-dev.txt
        exit /b 1
    )
    echo ==================================================
    echo [LINT] Ruff lint ve format kontrolu...
    echo ==================================================
    "%RUFF_EXE%" check .
    if errorlevel 1 exit /b 1
    "%RUFF_EXE%" format --check .
    if errorlevel 1 exit /b 1
    echo [OK] Kod kalitesi kontrolleri gecti.
    exit /b 0
)

if exist "%RUFF_EXE%" (
    echo ==================================================
    echo [0/2] Ruff lint kontrolu...
    echo ==================================================
    "%RUFF_EXE%" check .
    if errorlevel 1 (
        echo.
        echo [HATA] Lint hatalari var. Duzeltmek icin: venv\Scripts\ruff check --fix .
        if /i not "%~1"=="test" pause
        exit /b 1
    )
)

echo ==================================================
echo [1/2] Birim testleri calistiriliyor...
echo ==================================================
"%PYTHON_EXE%" -m unittest discover -s tests -v
if errorlevel 1 (
    echo.
    echo [HATA] Testler basarisiz oldu. Uygulama baslatilmadi.
    if /i not "%~1"=="test" pause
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
echo Duraklat: 'p'  ^|  Jest Komut: 'c'  ^|  Cizim/Rehber: 'd'  ^|  Cikis: 'q'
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
