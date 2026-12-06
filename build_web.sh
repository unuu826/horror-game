#!/usr/bin/env bash
# ESCAPE THE HOUSE 2.0 — вэб хувилбар (pygbag / WebAssembly) угсрах скрипт.
#
# Юу хийдэг вэ:
#   1) pygbag-аар тоглоомыг .apk (WebAssembly багц) болгоно;
#   2) pygbag-ийн Python runtime-ыг (pythons.js, cpython312/main.{js,wasm,data},
#      pygame-ce wheel, багцын индекс) репо доторх web/cdn/ руу татна;
#   3) index.html доторх https://pygame-web.github.io/cdn/0.9.3/ хаягуудыг
#      харьцангуй cdn/0.9.3/ болгож эргүүлнэ.
#
# Тиймээс сайт гадаад CDN-ээс хамаарахгүй: ~21MB runtime бүхэлдээ өөрийн
# хост (жишээ нь Vercel) дээрээс, нэг origin-оос татагдана. vercel.json нь
# /cdn/* замд урт cache-control тавьсан тул давтан нээхэд хөтчийн кэшээс ирнэ.
#
# Ажиллуулах:
#   ./build_web.sh                   # runtime байвал дахин татахгүй
#   ./build_web.sh --refresh-runtime # runtime-ыг CDN-ээс дахин татна
#
# Vercel: Framework Preset «Other», Build Command хоосон, Output Directory: web
set -euo pipefail
cd "$(dirname "$0")"

PY="./.venv/bin/python"
[ -x "$PY" ] || PY="python3"

STAGE="build/escape-the-house"
OUT="web"
CDN_VERSION="0.9.3"
CDN_BASE="https://pygame-web.github.io/cdn"
PYBUILD="cpython312" # pygbag-ийн ашигладаг Python хувилбар (main.py-ийн async loop-той)
WHEEL="pygame_ce-2.5.7-cp312-cp312-wasm32_bi_emscripten.whl"
CDN_DIR="$OUT/cdn"
RT_DIR="$CDN_DIR/$CDN_VERSION"
PKG_INDEX="$CDN_DIR/index-$CDN_VERSION-cp312.json"

# runtime-ыг CDN-ээс татах (зөвхөн шаардлагатай файлууд).
refresh_runtime() {
    echo "--- pygbag runtime татаж байна ($CDN_VERSION) ---"
    rm -rf "$CDN_DIR"
    mkdir -p "$RT_DIR/$PYBUILD" "$CDN_DIR/cp312" "$CDN_DIR/vt"
    local pairs=(
        "0.9.3/pythons.js|$RT_DIR/pythons.js"
        "0.9.3/cpythonrc.py|$RT_DIR/cpythonrc.py"
        "0.9.3/empty.html|$RT_DIR/empty.html"
        "0.9.3/empty.ogg|$RT_DIR/empty.ogg"
        "0.9.3/$PYBUILD/main.js|$RT_DIR/$PYBUILD/main.js"
        "0.9.3/$PYBUILD/main.wasm|$RT_DIR/$PYBUILD/main.wasm"
        "0.9.3/$PYBUILD/main.data|$RT_DIR/$PYBUILD/main.data"
        "index-$CDN_VERSION-cp312.json|$PKG_INDEX"
        "cp312/$WHEEL|$CDN_DIR/cp312/$WHEEL"
        # loader нь версийн фолдероос ДЭЭШЭЭ эдгээрийг динамикаар импортолдог
        "vtx.js|$CDN_DIR/vtx.js"
        "vt.js|$CDN_DIR/vt.js"
        "vt/xterm.js|$CDN_DIR/vt/xterm.js"
        "vt/xterm.css|$CDN_DIR/vt/xterm.css"
        "vt/xterm-addon-image.js|$CDN_DIR/vt/xterm-addon-image.js"
    )
    local pair src dst
    for pair in "${pairs[@]}"; do
        src="${pair%%|*}"
        dst="${pair##*|}"
        curl -fsSL --retry 3 --retry-delay 2 -o "$dst" "$CDN_BASE/$src"
        printf '  %6s  %s\n' "$(du -h "$dst" | cut -f1)" "${dst#"$OUT"/}"
    done
}

# pygbag runtime нь багцын индекс (index-0.9.3-cp312.json) болон pygame-ce
# wheel-ийг `PKG_BASE_DEFAULT = https://pygame-web.github.io/cdn/` -ээс татдаг.
# PEP0723 нь PYGPI орчны хувьсагчийг уншдаг тул cpythonrc.py-ийн төгсгөлд
# түүнийг өөрийн host-ын /cdn/ руу заасан жижиг блок нэмнэ.
localize_pkg_index() {
    "$PY" - "$RT_DIR/cpythonrc.py" <<'PYEOF'
import sys
from pathlib import Path

path = Path(sys.argv[1])
marker = "# === ESCAPE THE HOUSE: локаль багцын индекс ==="
src = path.read_text(encoding="utf-8")
block = """
# === ESCAPE THE HOUSE: локаль багцын индекс ===
# Runtime-ийг vendored cdn/-ээс үйлчлүүлэхэд багцын индекс болон wheel
# pygame-web.github.io-с биш, өөрийн origin-оос татагдана.
try:
    import platform as _pgb_platform
    _pgb_origin = _pgb_platform.window.location.origin.rstrip("/")
    if _pgb_origin.startswith("http"):
        os.environ["PYGPI"] = _pgb_origin + "/cdn/"
except Exception as _pgb_exc:  # desktop/simulator дээр platform.window байхгүй
    print("# pyrc: local cdn skipped:", _pgb_exc)
"""
if marker in src:
    src = src[: src.index(marker)]
path.write_text(src.rstrip("\n") + "\n" + block, encoding="utf-8")
print("--- cpythonrc.py: багцын индекс → /cdn/ ---")
PYEOF
}

# index.html болон багцын индексийг локал зам руу эргүүлэх.
localize_runtime_urls() {
    "$PY" - "$OUT/index.html" "$PKG_INDEX" "$CDN_VERSION" <<'PYEOF'
import json, re, sys
from pathlib import Path

index_path, pkg_index_path, version = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
upstream = f"https://pygame-web.github.io/cdn/{version}/"
local = f"cdn/{version}/"

html = index_path.read_text(encoding="utf-8")
html = html.replace(upstream, local)
# vtx.js нь `import(config.cdn + "../vt/xterm.js")` гэж модуль импорт хийдэг тул
# cdn нь ХАРЬЦАНГУЙ зам байвал Chrome түүнийг bare specifier гэж үзээд унадаг.
# Иймд config.cdn-ыг runtime-д абсолют (same-origin) URL болгоно.
html = html.replace(
    f'cdn : "{local}",',
    f'cdn : new URL("{local}", document.baseURI).href,',
)
# upstream дээр ч байхгүй (404) browserfs скриптийг хасна — нэг дугуй хүсэлт хэмнэнэ.
html = html.replace(f'<script src="{local}/browserfs.min.js"></script>', "")
index_path.write_text(html, encoding="utf-8")

if "browserfs" in html:
    raise SystemExit("АЛДАА: browserfs скриптийн мөр устсангүй")

leftover = re.findall(r"https?://pygame-web\.github\.io[^\"'\s]*", html)
if leftover:
    raise SystemExit(f"АЛДАА: index.html дотор CDN лавлагаа үлдлээ → {sorted(set(leftover))[:3]}")

# Багцын индекс дэх wheel-ийн суурь хаяг мөн локал болно.
pkg = json.loads(pkg_index_path.read_text(encoding="utf-8"))
pkg["-CDN-"] = "cdn/"
pkg_index_path.write_text(json.dumps(pkg, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")

print(f"--- index.html → {local} (гадаад CDN лавлагаагүй) ---")
PYEOF
}

# --- 1. runtime ---
if [ "${1:-}" = "--refresh-runtime" ] || [ ! -f "$RT_DIR/pythons.js" ]; then
    refresh_runtime
else
    echo "--- runtime бэлэн: $RT_DIR (шинэчлэхийг хүсвэл --refresh-runtime) ---"
fi

# --- 2. цэвэр staging (pygbag нь фолдерыг бүхэлд нь .apk болгодог) ---
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp main.py settings.py level_data.py entities.py audio.py ui.py "$STAGE"/
cp -R assets "$STAGE"/

# --- 3. pygbag build ---
"$PY" -m pygbag --build \
    --app_name escape-the-house \
    --title "ESCAPE THE HOUSE 2.0" \
    --width 1024 --height 704 \
    "$STAGE"

# --- 4. гарцыг web/ руу хуулах (web/cdn/ хэвээр үлдэнэ) ---
mkdir -p "$OUT"
rm -f "$OUT/index.html" "$OUT/escape-the-house.apk" "$OUT/escape-the-house.tar.gz" "$OUT/favicon.png"
cp -R "$STAGE/build/web/." "$OUT"/
# pygbag архивын нэрийг фолдерын нэрээр өгдөг тул "escape-the-house.apk" болно.

# --- 5. CDN хаягуудыг локал болгох ---
localize_runtime_urls
localize_pkg_index

echo "--- web/ бэлэн ---"
du -sh "$OUT" "$OUT/cdn"
ls -lh "$OUT"
