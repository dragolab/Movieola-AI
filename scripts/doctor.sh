#!/usr/bin/env bash
# Movieola AI — Controllo rapido delle dipendenze locali.
set -u

MOVIEOLA_NO_CD=1 source "$(dirname "$0")/env.sh"

ok=0
warn=0
fail=0

check_cmd() {
  local label="$1"
  local cmd="$2"
  local required="${3:-1}"
  if command -v "$cmd" >/dev/null 2>&1; then
    local path
    path="$(command -v "$cmd")"
    echo "[OK]   $label -> $path"
    ok=$((ok + 1))
  else
    if [ "$required" = "1" ]; then
      echo "[FAIL] $label ($cmd non trovato nel PATH)"
      fail=$((fail + 1))
    else
      echo "[WARN] $label ($cmd non trovato — opzionale)"
      warn=$((warn + 1))
    fi
  fi
}

echo "=== Movieola AI Doctor ==="
echo "MOVIEOLA_ROOT : $MOVIEOLA_ROOT"
echo "BRAND_JSON    : $BRAND_JSON"
echo "GHOST_EDITOR  : ${GHOST_EDITOR_DIR:-non trovato}"
echo ""

check_cmd "FFmpeg" "ffmpeg" 1
check_cmd "FFprobe" "ffprobe" 1
check_cmd "Python" "python" 1
check_cmd "Node.js" "node" 1
check_cmd "Whisper CLI" "whisper" 0
check_cmd "yt-dlp" "yt-dlp" 0

if python -c "import PIL" >/dev/null 2>&1; then
  echo "[OK]   Python Pillow (PIL)"
  ok=$((ok + 1))
else
  echo "[FAIL] Python Pillow mancante (pip install pillow)"
  fail=$((fail + 1))
fi

if python -c "import cv2" >/dev/null 2>&1; then
  echo "[OK]   Python OpenCV (cv2)"
  ok=$((ok + 1))
else
  echo "[WARN] Python OpenCV mancante (necessario per face_track.py)"
  warn=$((warn + 1))
fi

if [ -n "${GHOST_EDITOR_DIR:-}" ] && [ -f "$GHOST_EDITOR_DIR/scripts/build.mjs" ]; then
  echo "[OK]   Ghost Editor scripts ($GHOST_EDITOR_DIR)"
  ok=$((ok + 1))
else
  echo "[FAIL] Ghost Editor scripts non trovati"
  fail=$((fail + 1))
fi

if [ -f "$MOVIEOLA_ROOT/skills/core/hyperframes/SKILL.md" ]; then
  echo "[OK]   HyperFrames skill presente"
  ok=$((ok + 1))
else
  echo "[FAIL] HyperFrames skill mancante"
  fail=$((fail + 1))
fi

echo ""
echo "Risultato: $ok OK · $warn WARN · $fail FAIL"
[ "$fail" -eq 0 ]
