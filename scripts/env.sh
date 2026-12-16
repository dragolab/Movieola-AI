#!/usr/bin/env bash
# Movieola AI — Ambiente comune e portabile per tutti gli script della pipeline.
# Uso tipico (Git Bash su Windows, oppure bash su macOS/Linux):
#   WORK_ROOT="/percorso/cartella-lavoro" BRAND=studio-palmisano REEL=sp-reel-02 bash scripts/1-prepara.sh "video.mp4"

export PYTHONUTF8=1

SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MOVIEOLA_ROOT="$(cd "$SCRIPTS/.." && pwd)"
export MOVIEOLA_ROOT

# Rileva strumenti comuni su Windows (WinGet FFmpeg, Python, uv) senza hardcodare il nome utente
USER_HOME="${HOME:-$(cd ~ && pwd)}"
if [ -d "$USER_HOME/AppData/Local/Microsoft/WinGet/Packages" ]; then
  FFBIN="$(ls -d "$USER_HOME"/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_*/ffmpeg-*-full_build/bin 2>/dev/null | sort -V | tail -1 || true)"
  PYBIN="$(ls -d "$USER_HOME"/AppData/Local/Python/pythoncore-3.* 2>/dev/null | sort -V | tail -1 || true)"
  UVPY="$(ls -d "$USER_HOME"/AppData/Roaming/uv/python/cpython-3.11* 2>/dev/null | sort -V | tail -1 || true)"
  EXTRA_PATH=""
  for d in "$PYBIN" "$PYBIN/Scripts" "$FFBIN" "$UVPY" "$USER_HOME/.local/bin"; do
    [ -n "$d" ] && [ -d "$d" ] && EXTRA_PATH="${EXTRA_PATH:+$EXTRA_PATH:}$d"
  done
  [ -n "$EXTRA_PATH" ] && export PATH="$EXTRA_PATH:$PATH"
fi

# Interprete Python portabile: su macOS/Linux spesso esiste solo `python3`; su Windows a volte solo `py -3`.
# Se `python` non c'e', definiamo una funzione (esportata, cosi' vale anche per gli script bash figli).
if ! command -v python >/dev/null 2>&1; then
  if command -v python3 >/dev/null 2>&1; then
    python() { python3 "$@"; }
    export -f python 2>/dev/null || true
  elif command -v py >/dev/null 2>&1; then
    python() { py -3 "$@"; }
    export -f python 2>/dev/null || true
  fi
fi

# Individua Ghost Editor: priorita' a variabile esplicita, poi Movieola core, poi installazione globale
if [ -z "${GHOST_EDITOR_DIR:-}" ]; then
  if [ -d "$MOVIEOLA_ROOT/skills/core/ghost-editor/scripts" ]; then
    GHOST_EDITOR_DIR="$MOVIEOLA_ROOT/skills/core/ghost-editor"
  elif [ -d "$USER_HOME/.claude/skills/ghost-editor/scripts" ]; then
    GHOST_EDITOR_DIR="$USER_HOME/.claude/skills/ghost-editor"
  elif [ -d "$USER_HOME/.gemini/config/plugins/movieola-ai/skills/ghost-editor/scripts" ]; then
    GHOST_EDITOR_DIR="$USER_HOME/.gemini/config/plugins/movieola-ai/skills/ghost-editor"
  fi
fi
S="${GHOST_EDITOR_DIR:-}"
export GHOST_EDITOR_DIR S

# Cartella di lavoro dei progetti video (default: directory corrente)
WORK_ROOT="${WORK_ROOT:-$(pwd)}"
ROOT="$WORK_ROOT"
REEL="${REEL:-reel-01}"
BRAND="${BRAND:-}"
export WORK_ROOT ROOT REEL BRAND

# Risoluzione brand.json: 1) BRAND_JSON esplicito, 2) WORK_ROOT/brand.json, 3) MOVIEOLA_ROOT/brands/<BRAND>/brand.json
if [ -z "${BRAND_JSON:-}" ]; then
  if [ -f "$WORK_ROOT/brand.json" ]; then
    BRAND_JSON="$WORK_ROOT/brand.json"
  elif [ -n "$BRAND" ] && [ -f "$MOVIEOLA_ROOT/brands/$BRAND/brand.json" ]; then
    BRAND_JSON="$MOVIEOLA_ROOT/brands/$BRAND/brand.json"
  else
    BRAND_JSON="$MOVIEOLA_ROOT/brands/_template/brand.json"
  fi
fi
export BRAND_JSON

# Helper per leggere un campo (dot-path) da brand.json
brand_get() {
  local key="$1"
  local fallback="${2:-}"
  python - "$BRAND_JSON" "$key" "$fallback" <<'PY'
import json, sys
path, key, fallback = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    cur = data
    for part in key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            cur = None
            break
    if cur is None:
        print(fallback)
    elif isinstance(cur, bool):
        print("true" if cur else "false")
    else:
        print(cur)
except Exception:
    print(fallback)
PY
}

# Risoluzione directory asset del brand (es. "../Sigla & Logo SP" relativa a WORK_ROOT)
if [ -z "${BRAND_ASSETS:-}" ]; then
  _cfg_assets="$(brand_get "post.assetsDir" "")"
  if [ -n "$_cfg_assets" ]; then
    if [[ "$_cfg_assets" = /* ]] || [[ "$_cfg_assets" =~ ^[A-Za-z]: ]]; then
      BRAND_ASSETS="$_cfg_assets"
    else
      BRAND_ASSETS="$WORK_ROOT/$_cfg_assets"
    fi
  fi
fi
BRAND="${BRAND_ASSETS:-}"
export BRAND_ASSETS BRAND

# Cartella progetti e output finali (compatibile sia con "03 Progetti"/"02 Finali" sia con "projects"/"finals")
if [ -d "$WORK_ROOT/03 Progetti" ] || [ -d "$WORK_ROOT/02 Finali" ]; then
  PROJECTS_DIR="${PROJECTS_DIR:-$WORK_ROOT/03 Progetti}"
  FINALS_DIR="${FINALS_DIR:-$WORK_ROOT/02 Finali}"
else
  PROJECTS_DIR="${PROJECTS_DIR:-$WORK_ROOT/projects}"
  FINALS_DIR="${FINALS_DIR:-$WORK_ROOT/finals}"
fi
mkdir -p "$PROJECTS_DIR/$REEL" "$FINALS_DIR"

# Ghost Editor non regge gli spazi nei percorsi: crea junction (Windows) o symlink (Unix) in $HOME/reels/$REEL
SAFE_REELS_DIR="${MOVIEOLA_SAFE_DIR:-$USER_HOME/reels}"
P="$SAFE_REELS_DIR/$REEL"
mkdir -p "$SAFE_REELS_DIR"
if [ ! -e "$P" ]; then
  if command -v cygpath >/dev/null 2>&1; then
    cmd //c mklink //J "$(cygpath -w "$P")" "$(cygpath -w "$PROJECTS_DIR/$REEL")" >/dev/null
  else
    ln -s "$PROJECTS_DIR/$REEL" "$P"
  fi
fi
export PROJECTS_DIR FINALS_DIR P

if [ "${MOVIEOLA_NO_CD:-0}" != "1" ]; then
  cd "$P"
fi
