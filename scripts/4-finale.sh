#!/usr/bin/env bash
# 4-finale.sh "<titolo breve>" — QA automatico + render finale 1080x1920 + post-produzione brand + contact check.
set -e
source "$(dirname "$0")/env.sh"

T="${1:-$REEL}"
[ -n "$S" ] || { echo "Errore: Ghost Editor non trovato. Imposta GHOST_EDITOR_DIR."; exit 1; }

W="$(brand_get "delivery.width" "1080")"
H="$(brand_get "delivery.height" "1920")"
CRF_FINAL="$(brand_get "delivery.crfFinal" "17")"

if [ "${SKIP_QA:-0}" != "1" ]; then
  python "$SCRIPTS/qa_reel.py" "$P/reel.json" --brand "$BRAND_JSON" --strict-words
fi

node "$S/scripts/build.mjs" "$P" 2>&1 | grep -A8 WARN || true
python "$SCRIPTS/polish_html.py" "$P/index.html" --brand "$BRAND_JSON"
python "$S/scripts/finals.py" render "$P" --out "$P/finals" --code "$REEL" --style Clean --title "$T" --force --no-nomusic 2>&1 | grep -v '%|' | tail -3

OUT="$FINALS_DIR/$T.mp4"
bash "$SCRIPTS/post.sh" "$P/finals/$REEL - Clean.mp4" "$OUT" "$W" "$H" "$CRF_FINAL"

i=0
for t in 0.5 5 15 30 45 60 75 90; do
  ffmpeg -v error -y -ss "$t" -i "$OUT" -frames:v 1 -vf scale=180:320 "build/c_$i.png" 2>/dev/null && i=$((i + 1)) || true
done
if [ "$i" -gt 0 ]; then
  ffmpeg -v error -y -i "build/c_%d.png" -vf "tile=${i}x1" -frames:v 1 -update 1 build/final-check.jpg
  rm -f build/c_*.png
fi
echo "-> $OUT"
