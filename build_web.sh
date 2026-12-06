#!/usr/bin/env bash
# ESCAPE THE HOUSE 2.0 — вэб хувилбар (pygbag / WebAssembly) угсрах скрипт.
#
# Яагаад staging фолдер ашигладаг вэ: pygbag нь өгсөн фолдерыг бүхэлд нь
# .apk болгож багцладаг тул тоглоомын файлуудыг л хуулж, .venv, build,
# screenshot зэргийг багцад оруулахгүй.
#
# Үр дүн: web/ фолдер (index.html + escape-the-house.apk + favicon.png).
# Түүнийг Vercel зэрэг статик хост дээр байрлуулна:
#   Vercel → Framework Preset: Other, Build Command: (хоосон), Output Directory: web
#
# Ажиллуулах:  ./build_web.sh
set -euo pipefail
cd "$(dirname "$0")"

PY="./.venv/bin/python"
[ -x "$PY" ] || PY="python3"

STAGE="build/escape-the-house"
OUT="web"

rm -rf "$STAGE" "$OUT"
mkdir -p "$STAGE"

# Зөвхөн тоглоомд хэрэгтэй файлууд (main.py заавал staging-ийн язгуурт байна).
cp main.py settings.py level_data.py entities.py audio.py ui.py "$STAGE"/
cp -R assets "$STAGE"/

"$PY" -m pygbag --build \
    --app_name escape-the-house \
    --title "ESCAPE THE HOUSE 2.0" \
    --width 1024 --height 704 \
    "$STAGE"

mkdir -p "$OUT"
cp -R "$STAGE/build/web/." "$OUT"/
# pygbag архивын нэрийг фолдерын нэрээр өгдөг тул "escape-the-house.apk" болно.

echo "--- web/ бэлэн ---"
ls -lh "$OUT"
