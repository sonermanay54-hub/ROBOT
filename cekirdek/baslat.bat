@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python bulunamadi. python.org adresinden Python 3.11 veya ustunu kur,
  echo kurarken "Add python.exe to PATH" kutusunu isaretle, sonra yeniden dene.
  pause
  exit /b 1
)
if not exist .venv\tamam (
  echo Ilk kurulum: gerekli paketler bu klasore indiriliyor...
  python -m venv .venv || goto hata
  .venv\Scripts\python -m pip install --disable-pip-version-check "mujoco==4.2.0" numpy pillow || goto hata
  echo tamam> .venv\tamam
)
.venv\Scripts\python demo\canli.py %1
if errorlevel 1 goto hata
exit /b 0
:hata
echo.
echo Bir sorun oldu. Yukaridaki yaziyi kopyalayip bana gonder.
pause
exit /b 1
