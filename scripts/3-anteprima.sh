#!/usr/bin/env bash
# 3-anteprima.sh "<titolo breve>" — QA automatico + build + polish HTML + contact sheet + anteprima 720p.
set -e
source "$(dirname "$0")/env.sh"

T="${1:-$REEL}"
[ -n "$S" ] || { echo "Errore: Ghost Editor non trovato. Imposta GHOST_EDITOR_DIR."; exit 1; }
CRF_PREV="$(brand_get "delivery.crfPreview" "23")"

if [ "${SKIP_QA:-0}" != "1" ]; then
  python "$SCRIPTS/qa_reel.py" "$P/reel.json" --brand "$BRAND_JSON"
fi

node "$S/scripts/build.mjs" "$P" 2>&1 | tee build/build.log | tail -20
python "$SCRIPTS/polish_html.py" "$P/index.html" --brand "$BRAND_JSON"
python "$S/scripts/approval_sheet.py" "$P" --no-build 2>&1 | tail -2
python "$SCRIPTS/contact.py" build/approval.html build/review-a.jpg 0
python "$SCRIPTS/contact.py" build/approval.html build/review-b.jpg 12
python "$S/scripts/finals.py" preview "$P" --out "$P/finals" --code "$REEL" --style Clean --title "$T" 2>&1 | grep -v '%|' | tail -3
bash "$SCRIPTS/post.sh" "$P/finals/$REEL - Clean (preview).mp4" "$FINALS_DIR/$T (anteprima).mp4" 720 1280 "$CRF_PREV"
