@echo off
chcp 65001 >nul
REM ==========================================================
REM  ESCAPE THE HOUSE — Windows .exe болгох скрипт
REM
REM  Хэрэглэх заавар:
REM   1. Python суулгасан байх (python.org, "Add to PATH" чагтлана)
REM   2. Энэ .bat файлыг тоглоомын хавтаст байрлуулна
REM   3. Хоёр товшино (double click) — өөрөө бүгдийг хийнэ
REM   4. Дуусахад dist\EscapeTheHouse.exe файл үүснэ
REM ==========================================================

python -m pip install --upgrade pip
python -m pip install pygame pyinstaller

if not exist assets mkdir assets
if not exist assets\sounds mkdir assets\sounds

python -m PyInstaller --noconfirm --onefile --windowed ^
  --name EscapeTheHouse ^
  --add-data "assets;assets" ^
  main.py

echo.
echo ==========================================================
echo  БЭЛЭН: dist\EscapeTheHouse.exe
echo  Энэ нэг файлыг л найзууддаа илгээхэд хангалтна.
echo ==========================================================
pause
