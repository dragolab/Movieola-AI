#!/usr/bin/env bash
# 2-audio.sh — Pulizia voce (DeepFilterNet + EQ + de-esser + compressione + loudnorm) e confronto A/B 15s.
set -e
source "$(dirname "$0")/env.sh"

[ -n "$S" ] || { echo "Errore: Ghost Editor non trovato. Imposta GHOST_EDITOR_DIR."; exit 1; }

DEFAULT_AF="highpass=f=80,equalizer=f=220:t=q:w=1.2:g=1.5,equalizer=f=450:t=q:w=1.5:g=-1.5,equalizer=f=3200:t=q:w=1.4:g=2,deesser=i=0.3,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=120:makeup=2,loudnorm=I=-16:TP=-1.5:LRA=7"
AF="$(brand_get "audio.eqFilter" "$DEFAULT_AF")"

bash "$S/scripts/denoise.sh" assets/talk.mp4 build/voice-clean.wav
[ -f assets/talk.orig.mp4 ] || cp assets/talk.mp4 assets/talk.orig.mp4

ffmpeg -v error -y -i assets/talk.orig.mp4 -i build/voice-clean.wav -map 0:v -map 1:a -c:v copy -af "$AF" -ar 48000 -c:a aac -b:a 256k -shortest assets/talk.mp4
ffmpeg -hide_banner -i assets/talk.mp4 -af loudnorm=print_format=summary -f null - 2>&1 | grep -E "Input (Integrated|True Peak)" || true

AT="${AB_AT:-20}"
ffmpeg -v error -y -ss "$AT" -t 15 -i raw.mp4 -vn -c:a aac -b:a 192k build/audio-prima.m4a
ffmpeg -v error -y -ss "$AT" -t 15 -i assets/talk.mp4 -vn -c:a aac -b:a 192k build/audio-dopo.m4a
