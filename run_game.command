#!/bin/bash
# ESCAPE THE HOUSE — macOS дээр хоёр товшиж ажиллуулах файл.
#
# Finder дээр энэ файл дээр хоёр товшвол Terminal нээгдэж тоглоом эхэлнэ.
# Анх удаа ажиллуулахад pygame-г автоматаар суулгана (1-2 минут).

cd "$(dirname "$0")" || exit 1

if [ ! -d ".venv" ]; then
  echo "Эхний удаа: Python орчин бэлдэж байна..."
  python3 -m venv .venv || {
    echo "python3 олдсонгүй. https://www.python.org/downloads/ -аас Python суулгана уу."
    read -r -p "Enter дарж хаана..."
    exit 1
  }
  ./.venv/bin/python -m pip install --upgrade pip
  ./.venv/bin/python -m pip install pygame
fi

./.venv/bin/python main.py
