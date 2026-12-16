#!/usr/bin/env bash
# post.sh IN OUT W H CRF — Applica watermark/logo e sigla finale letti da brand.json.
# Se il brand non ha logo o sigla configurati/presenti, gestisce automaticamente i casi parziali.
set -e
source "$(dirname "$0")/env.sh"

IN="$1"; OUT="$2"; W="$3"; H="$4"; CRF="${5:-18}"

BUG_FROM="${BUG_FROM:-$(brand_get "post.bugFromSec" "4.65")}"
BUG_WIDTH_PCT="$(brand_get "post.bugWidthPct" "10")"
BUG_X_PCT="$(brand_get "post.bugXPercent" "5")"
BUG_Y_PERMILLE="$(brand_get "post.bugYPermille" "125")"
BUG_OPACITY="$(brand_get "post.bugOpacity" "0.92")"
BUG_RADIUS="$(brand_get "post.bugCornerRadius" "64")"

SS="$(brand_get "post.outroStartSec" "0.80")"
SL="$(brand_get "post.outroDurationSec" "6.2")"
XF="$(brand_get "post.outroFadeSec" "0.5")"
SIGLA_GAIN="$(brand_get "post.outroGainDb" "5dB")"

HAS_BUG=0
HAS_OUTRO=0
[ -f "brand/mark-300.png" ] && HAS_BUG=1
[ -f "brand/sigla-v.mov" ] && HAS_OUTRO=1

if [ "$HAS_BUG" -eq 1 ]; then
  python - "$BUG_RADIUS" <<'PY'
import sys
from PIL import Image, ImageDraw
radius = int(float(sys.argv[1]))
m = Image.open("brand/mark-300.png").convert("RGBA")
mask = Image.new("L", m.size, 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, m.size[0]-1, m.size[1]-1], radius=radius, fill=255)
m.putalpha(mask)
m.save("brand/mark-bug.png")
PY
fi

D="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")"
BW=$(( W * BUG_WIDTH_PCT / 100 ))
BX=$(( W * BUG_X_PCT / 100 ))
BY=$(( H * BUG_Y_PERMILLE / 1000 ))
OFF="$(python -c "print(round(max(0.0, float('$D') - float('$XF')), 3))")"
AFADE_ST="$(python -c "print(round(max(0.0, float('$SL') - 0.8), 3))")"

if [ "$HAS_BUG" -eq 1 ] && [ "$HAS_OUTRO" -eq 1 ]; then
  ffmpeg -v error -y -i "$IN" -i brand/mark-bug.png -ss "$SS" -t "$SL" -i brand/sigla-v.mov -filter_complex "
[1:v]scale=$BW:-1,format=rgba,colorchannelmixer=aa=$BUG_OPACITY[bug];
[0:v][bug]overlay=$BX:$BY:enable='gte(t,$BUG_FROM)'[v0];
[2:v]scale=$W:$H,fps=30,format=yuv420p,setsar=1,settb=1/30[s];
[v0]fps=30,format=yuv420p,setsar=1,settb=1/30[v0f];
[v0f][s]xfade=transition=fade:duration=$XF:offset=$OFF[v];
[2:a]aformat=sample_rates=48000:channel_layouts=stereo,afade=t=out:st=$AFADE_ST:d=0.8,volume=$SIGLA_GAIN[sa];
[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a0];
[a0][sa]acrossfade=d=$XF[a]" \
    -map "[v]" -map "[a]" -c:v libx264 -preset medium -crf "$CRF" -pix_fmt yuv420p -profile:v high -c:a aac -b:a 256k -movflags +faststart "$OUT"
elif [ "$HAS_BUG" -eq 1 ]; then
  ffmpeg -v error -y -i "$IN" -i brand/mark-bug.png -filter_complex "
[1:v]scale=$BW:-1,format=rgba,colorchannelmixer=aa=$BUG_OPACITY[bug];
[0:v][bug]overlay=$BX:$BY:enable='gte(t,$BUG_FROM)',fps=30,format=yuv420p,setsar=1[v]" \
    -map "[v]" -map 0:a -c:v libx264 -preset medium -crf "$CRF" -pix_fmt yuv420p -profile:v high -c:a aac -b:a 256k -movflags +faststart "$OUT"
elif [ "$HAS_OUTRO" -eq 1 ]; then
  ffmpeg -v error -y -i "$IN" -ss "$SS" -t "$SL" -i brand/sigla-v.mov -filter_complex "
[1:v]scale=$W:$H,fps=30,format=yuv420p,setsar=1,settb=1/30[s];
[0:v]fps=30,format=yuv420p,setsar=1,settb=1/30[v0f];
[v0f][s]xfade=transition=fade:duration=$XF:offset=$OFF[v];
[1:a]aformat=sample_rates=48000:channel_layouts=stereo,afade=t=out:st=$AFADE_ST:d=0.8,volume=$SIGLA_GAIN[sa];
[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a0];
[a0][sa]acrossfade=d=$XF[a]" \
    -map "[v]" -map "[a]" -c:v libx264 -preset medium -crf "$CRF" -pix_fmt yuv420p -profile:v high -c:a aac -b:a 256k -movflags +faststart "$OUT"
else
  ffmpeg -v error -y -i "$IN" -c:v libx264 -preset medium -crf "$CRF" -pix_fmt yuv420p -profile:v high -c:a aac -b:a 256k -movflags +faststart "$OUT"
fi

ffprobe -v error -show_entries format=duration:stream=width,height -of compact "$OUT"
ffmpeg -hide_banner -i "$OUT" -af loudnorm=print_format=summary -f null - 2>&1 | grep -E "Input (Integrated|True Peak)" || true
