@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".ortam\tamam" goto calis
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))"
if errorlevel 1 (
  echo Python 3.11 veya yenisi gerekli: python.org
  pause
  exit /b 1
)
echo Ilk kurulum, birkac dakika surebilir...
%PY% -m venv .ortam || goto hata
".ortam\Scripts\python.exe" -m pip install -r requirements.txt || goto hata
echo ok> ".ortam\tamam"
:calis
".ortam\Scripts\python.exe" -m robot_algilama %*
if errorlevel 1 pause
exit /b
:hata
echo Kurulum tamamlanamadi. Internet baglantisini denetleyip yeniden deneyin.
pause
exit /b 1
