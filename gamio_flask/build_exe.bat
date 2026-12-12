@echo off
REM Builds dist\Gamio\Gamio.exe  (run this on Windows, from this folder)
setlocal
cd /d "%~dp0"

if not exist build_venv (
    echo Creating build environment...
    python -m venv build_venv || goto :fail
)
call build_venv\Scripts\activate.bat || goto :fail

echo Installing packages...
python -m pip install --upgrade pip || goto :fail
pip install -r requirements.txt pyinstaller || goto :fail

echo Building...
pyinstaller gamio.spec --noconfirm --clean || goto :fail

copy /Y README_EXE.txt dist\Gamio\README_EXE.txt >nul
echo.
echo Done.  Your program is in:  %cd%\dist\Gamio\Gamio.exe
echo Copy the whole dist\Gamio folder to any computer that has XAMPP (MySQL).
pause
exit /b 0

:fail
echo.
echo Build failed. Read the messages above.
echo If it complains about Python 3.14, install Python 3.12 or 3.13 and try again.
pause
exit /b 1
