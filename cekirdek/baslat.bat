@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
for %%v in (3.14 3.13 3.12 3.11) do if not defined PY (
  py -%%v -c "import sys" >nul 2>nul && set "PY=py -%%v"
)
if not defined PY (
  python -c "import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 14))" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python 3.11, 3.12, 3.13 veya 3.14 bulunamadi. python.org adresinden kur,
  echo kurarken "Add python.exe to PATH" kutusunu isaretle, sonra yeniden dene.
  pause
  exit /b 1
)
if not exist .venv\tamam (
  echo Ilk kurulum: gerekli paketler bu klasore indiriliyor...
  %PY% -m venv .venv || goto hata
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
