#!/usr/bin/env bash
# Copy the app's source + payload into build/linux/stage/midistudio
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/build/linux/stage/midistudio"
rm -rf "$OUT"
mkdir -p "$OUT"

REQUIRED="main gui midi_io audio_backend app_resources theory sys_platform speech"
for m in $REQUIRED; do
    [ -f "$ROOT/$m.py" ] || { echo "ERROR: missing $m.py" >&2; exit 1; }
done

for f in "$ROOT"/*.py; do
    b="$(basename "$f")"
    case "$b" in
        test_*|patch_*|harness*|models.py) continue ;;
    esac
    cp "$f" "$OUT/"
done
cp "$ROOT/packaging/linux/selftest.py" "$OUT/"
# v22ze-198: the User Guide travels with the AppImage (Help > User Guide works offline)
[ -f "$ROOT/docs/MIDI-Studio-User-Guide.pdf" ] && cp "$ROOT/docs/MIDI-Studio-User-Guide.pdf" "$OUT/"
# v22ze-382: the text and Word versions (Help > User Guide (text) / (Word))
for ext in txt docx; do [ -f "$ROOT/docs/MIDI-Studio-User-Guide.$ext" ] && cp "$ROOT/docs/MIDI-Studio-User-Guide.$ext" "$OUT/" || true; done
# v22ze-264: the Lions emblem travels only when the official build wrote it
[ -f "$ROOT/lions_emblem.png" ] && cp "$ROOT/lions_emblem.png" "$OUT/" || true

for sub in lib sound; do
    if [ -d "$ROOT/packaging/linux/payload/$sub" ] && \
       find "$ROOT/packaging/linux/payload/$sub" -type f ! -name .gitkeep | grep -q .; then
        cp -a "$ROOT/packaging/linux/payload/$sub" "$OUT/$sub"
        rm -f "$OUT/$sub/.gitkeep"
        echo "payload: bundled $sub/"
    else
        echo "payload: no $sub/ (will use system one)"
    fi
done
python3 -m py_compile "$OUT"/*.py
rm -rf "$OUT/__pycache__"
echo "staged: $OUT"
