#!/usr/bin/env bash
# 1-prepara.sh "<video o cartella progetto>" [video2 video3 ...]
# Supporta:
#   - 1 video parlato
#   - 1 video visivo / senza parlato (B-roll, spot, demo, muto)
#   - N video / immagini / audio nello stesso progetto (Multi-Clip Media Bin)
# Opzioni modulari controllabili da Movieola Studio o variabili d'ambiente:
#   OPT_NO_SPEECH=0|1   OPT_TRANSCRIBE=1|0   OPT_FACETRACK=1|0
#   OPT_AUTOCUT=1|0     OPT_SHEET=1|0        OPT_NORMALIZE=1|0
set -e
source "$(dirname "$0")/env.sh"

OPT_NO_SPEECH="${OPT_NO_SPEECH:-0}"
OPT_TRANSCRIBE="${OPT_TRANSCRIBE:-1}"
OPT_FACETRACK="${OPT_FACETRACK:-1}"
OPT_AUTOCUT="${OPT_AUTOCUT:-1}"
OPT_SHEET="${OPT_SHEET:-1}"
OPT_NORMALIZE="${OPT_NORMALIZE:-1}"

if [ "$OPT_NO_SPEECH" = "1" ]; then
  OPT_TRANSCRIBE=0
  OPT_AUTOCUT=0
fi

LANG_CODE="$(brand_get "language" "it")"
MARK_FILE="$(brand_get "post.markFile" "")"
LOGO_FULL="$(brand_get "post.logoFullFile" "")"
OUTRO_FILE="$(brand_get "post.outroFile" "")"

mkdir -p build brand assets media

# Copia eventuali file passati come argomenti dentro media/ (se multipli) o raw.mp4 (se singolo)
if [ "$#" -gt 1 ]; then
  IDX=1
  for ARG in "$@"; do
    if [ -f "$ARG" ]; then
      BASE="$(basename "$ARG")"
      cp "$ARG" "media/$(printf '%02d' "$IDX")-$BASE"
      IDX=$((IDX + 1))
    fi
  done
elif [ -n "$1" ] && [ -f "$1" ]; then
  cp "$1" raw.mp4
fi

# Scegli la clip sorgente principale per preparazione/trascrizione:
# 1) raw.mp4 se presente  2) prima clip video in media/ o project.json
PRIMARY_SRC=""
if [ -f "raw.mp4" ]; then
  PRIMARY_SRC="raw.mp4"
else
  PRIMARY_SRC="$(python - <<'PY'
import json, os, glob
if os.path.isfile("project.json"):
    try:
        d = json.load(open("project.json", encoding="utf-8"))
        assets = sorted(d.get("assets") or [], key=lambda x: x.get("order", 0))
        vids = [a for a in assets if a.get("kind") == "video" and os.path.isfile(a.get("path", ""))]
        mains = [a for a in vids if a.get("role") == "main"]
        pick = (mains or vids)[0]["path"] if (mains or vids) else ""
        if pick:
            print(pick)
            raise SystemExit(0)
    except SystemExit:
        raise
    except Exception:
        pass
for ext in ("*.mp4", "*.mov", "*.mkv", "*.webm", "*.m4v"):
    found = sorted(glob.glob(os.path.join("media", ext)))
    if found:
        print(found[0])
        raise SystemExit(0)
PY
)"
fi

if [ -z "$PRIMARY_SRC" ] || [ ! -f "$PRIMARY_SRC" ]; then
  echo "[ERR] Nessun file video trovato. Uso: REEL=<nome> BRAND=<brand> bash 1-prepara.sh <video1> [video2 ...]"
  exit 1
fi

if [ "$PRIMARY_SRC" != "raw.mp4" ]; then
  cp "$PRIMARY_SRC" raw.mp4
fi

# Genera inventario multi-clip (build/media-inventory.json) per agenti AI e script
python - <<'PY'
import glob, json, os, subprocess
files = []
if os.path.isfile("project.json"):
    try:
        d = json.load(open("project.json", encoding="utf-8"))
        for a in d.get("assets") or []:
            if a.get("path") and os.path.isfile(a["path"]):
                files.append(a)
    except Exception:
        pass
if not files and os.path.isdir("media"):
    for idx, p in enumerate(sorted(glob.glob("media/*"))):
        if os.path.isfile(p):
            files.append({"name": os.path.basename(p), "path": os.path.abspath(p), "role": "main", "order": idx})
if not files and os.path.isfile("raw.mp4"):
    files.append({"name": "raw.mp4", "path": os.path.abspath("raw.mp4"), "role": "main", "order": 0})
json.dump({"count": len(files), "assets": files}, open("build/media-inventory.json", "w", encoding="utf-8"), indent=2)
print(f"[INFO] Inventario media aggiornato: {len(files)} file nel progetto.")
PY

if [ -n "$BRAND_ASSETS" ] && [ -d "$BRAND_ASSETS" ]; then
  [ -n "$MARK_FILE" ] && [ -f "$BRAND_ASSETS/$MARK_FILE" ] && cp "$BRAND_ASSETS/$MARK_FILE" brand/mark.png
  [ -n "$LOGO_FULL" ] && [ -f "$BRAND_ASSETS/$LOGO_FULL" ] && cp "$BRAND_ASSETS/$LOGO_FULL" brand/logo-full.png
  [ -n "$OUTRO_FILE" ] && [ -f "$BRAND_ASSETS/$OUTRO_FILE" ] && cp "$BRAND_ASSETS/$OUTRO_FILE" brand/sigla-v.mov
fi

if [ -f "brand/mark.png" ]; then
  python - <<'PY'
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
Image.open("brand/mark.png").convert("RGB").resize((300, 300), Image.LANCZOS).save("brand/mark-300.png")
PY
fi

ffprobe -v error -show_entries format=duration:stream=codec_type,width,height,r_frame_rate -of compact raw.mp4 || true
HAS_AUDIO="$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_type -of csv=p=0 raw.mp4 2>/dev/null || true)"

if [ -n "$S" ] && [ "$OPT_NORMALIZE" = "1" ] && [ -n "$HAS_AUDIO" ] && [ "$OPT_NO_SPEECH" != "1" ]; then
  bash "$S/scripts/prep.sh" raw.mp4 "$P" | tail -3
else
  if [ "$OPT_NORMALIZE" = "1" ] && [ -n "$HAS_AUDIO" ]; then
    ffmpeg -v error -y -i raw.mp4 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -af "loudnorm=I=-16:TP=-1.5:LRA=9" -c:a aac -b:a 256k assets/talk.mp4
  else
    cp raw.mp4 assets/talk.mp4
  fi
fi

if [ "$OPT_SHEET" = "1" ]; then
  ffmpeg -v error -y -i assets/talk.mp4 -vf "fps=1/4,scale=216:-2,tile=6x3" -frames:v 1 -update 1 build/sheet.jpg 2>/dev/null || true
fi

if [ "$OPT_TRANSCRIBE" = "1" ] && [ -n "$HAS_AUDIO" ] && [ -n "$S" ]; then
  python "$S/scripts/transcribe.py" assets/talk.mp4 --out build/words.whisper.json --lang "$LANG_CODE" 2>&1 | grep -v '%|' | tail -40 || true
fi

WORD_COUNT="$(python - <<'PY'
import json, os
p = "build/words.whisper.json"
if not os.path.isfile(p):
    print(0)
else:
    try:
        d = json.load(open(p, encoding="utf-8"))
        txt = (d.get("text") or "").strip() if isinstance(d, dict) else ""
        print(len(txt.split()) if txt else 0)
    except Exception:
        print(0)
PY
)"

if [ "$WORD_COUNT" -eq 0 ]; then
  echo "[INFO] Nessuna parola parlata rilevata (o modalità video visivo attiva): salto taglio pause vocali."
  cat > build/words.whisper.json <<'JSON'
{
  "text": "",
  "noSpeech": true,
  "segments": []
}
JSON
else
  if [ "$OPT_AUTOCUT" = "1" ] && [ -n "$S" ]; then
    python "$S/scripts/autocut.py" assets/talk.mp4 --noise -30 2>&1 | tail -3 || echo "[INFO] Autocut saltato (nessun segmento pausa rilevato)."
  fi
fi

if [ "$OPT_FACETRACK" = "1" ] && [ -n "$S" ]; then
  python "$S/scripts/face_track.py" assets/talk.mp4 --out build/face.json 2>&1 | tail -1 || echo "[INFO] Face track saltato (nessun volto rilevato)."
fi

echo "[OK] Preparazione completata (parole rilevate: $WORD_COUNT)."
