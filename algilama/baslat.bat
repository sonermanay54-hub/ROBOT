@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "requirements.txt" goto cikar
if exist ".ortam\tamam" goto calis
set "PY="
for %%v in (3.14 3.13 3.12 3.11) do if not defined PY (
  py -%%v -c "import sys" >nul 2>nul && set "PY=py -%%v"
)
if not defined PY (
  python -c "import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 14))" >nul 2>nul && set "PY=python"
)
if not defined PY goto python
echo Ilk kurulum, birkac dakika surebilir...
%PY% -m venv --clear .ortam || goto hata
".ortam\Scripts\python.exe" -m pip install -r requirements.txt || goto hata
echo ok> ".ortam\tamam"
:calis
".ortam\Scripts\python.exe" -m robot_algilama %*
if errorlevel 1 pause
exit /b
:cikar
echo Once zip dosyasini bir klasore cikarin, sonra oradaki baslat.bat dosyasini acin.
pause
exit /b 1
:python
echo Python 3.11, 3.12, 3.13 veya 3.14 bulunamadi. python.org adresinden 3.13 kurun.
echo Kurulumda "Add python.exe to PATH" isaretli olsun. Python 3.15 henuz olmuyor.
pause
exit /b 1
:hata
echo Kurulum tamamlanamadi. Yukaridaki hatanin resmini cekin.
echo Internet baglantisi veya disk yeri eksik olabilir. Duzeltip yeniden acin.
pause
exit /b 1
