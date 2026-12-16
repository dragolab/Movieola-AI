#!/usr/bin/env bash
# Movieola AI — Installer universale multi-harness per macOS, Linux e Git Bash.
# Esempi:
#   bash install.sh --target antigravity --tier all
#   bash install.sh --target all --tier core --mode link
#   bash install.sh --target project --project-dir "/path/to/video-workspace" --brand studio-palmisano
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="antigravity"
TIER="all"
MODE="link"
PROJECT_DIR=""
BRAND=""

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --tier) TIER="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --project-dir) PROJECT_DIR="$2"; shift 2 ;;
    --brand) BRAND="$2"; shift 2 ;;
    -h|--help)
      echo "Uso: bash install.sh [--target antigravity|claude|codex|cursor|gemini|opencode|project|all] [--tier core|all] [--mode link|copy] [--project-dir PATH] [--brand ID]"
      exit 0
      ;;
    *) echo "Opzione sconosciuta: $1"; exit 1 ;;
  esac
done

link_or_copy_dir() {
  local src="$1"
  local dst="$2"
  local entry_mode="${3:-$MODE}"
  mkdir -p "$(dirname "$dst")"
  if [ -L "$dst" ]; then
    rm -f "$dst"
  elif [ -d "$dst" ]; then
    rm -rf "$dst"
  fi
  if [ "$entry_mode" = "link" ]; then
    if command -v cygpath >/dev/null 2>&1; then
      cmd //c mklink //J "$(cygpath -w "$dst")" "$(cygpath -w "$src")" >/dev/null
    else
      ln -s "$src" "$dst"
    fi
  else
    cp -R "$src" "$dst"
  fi
}

install_skills_flat() {
  local dest="$1"
  local tier="$2"
  local entry_mode="${3:-$MODE}"
  mkdir -p "$dest"
  local count=0
  local tiers="core"
  [ "$tier" = "all" ] && tiers="core extra"
  for t in $tiers; do
    for d in "$REPO_ROOT/skills/$t"/*; do
      [ -d "$d" ] || continue
      link_or_copy_dir "$d" "$dest/$(basename "$d")" "$entry_mode"
      count=$((count + 1))
    done
  done
  echo "[OK] Installate $count skill ($tier) in $dest ($entry_mode)"
}

install_antigravity() {
  local plugins_root="$HOME/.gemini/config/plugins"
  local core_plugin="$plugins_root/movieola-ai"
  mkdir -p "$core_plugin/skills" "$core_plugin/rules" "$core_plugin/agents" "$core_plugin/assets"

  local logo_line=""
  if [ -f "$REPO_ROOT/assets/logo.png" ]; then
    cp "$REPO_ROOT/assets/logo.png" "$core_plugin/assets/logo.png"
    logo_line='  "logo": "assets/logo.png",'
  fi

  cat > "$core_plugin/plugin.json" <<JSON
{
  "name": "movieola-ai",
  "displayName": "Movieola AI",
  "version": "1.0.0",
$logo_line
  "description": "Core AI video editing suite: Movieola workflow orchestrator, Ghost Editor, HyperFrames, FFmpeg, motion doctrine, captions, and automated QA.",
  "author": {
    "name": "Drago Labs",
    "url": "https://github.com/dragolab"
  },
  "homepage": "https://github.com/dragolab/Movieola-AI",
  "repository": "https://github.com/dragolab/Movieola-AI",
  "suggestedPrompts": [
    "Prepara e monta un nuovo reel seguendo le linee guida del brand",
    "Esegui il controllo QA su reel.json e verifica i contact sheet",
    "Crea un nuovo profilo brand partendo dal template Movieola AI"
  ]
}
JSON

  {
    cat "$REPO_ROOT/rules/AGENTS.md"
    printf "\n## Percorso Repository Movieola AI\n- Root: \`%s\`\n- Linee guida generali: \`%s/guidelines/GENERAL.md\`\n- Profili brand: \`%s/brands/\`\n- Script pipeline: \`%s/scripts/\`\n" "$REPO_ROOT" "$REPO_ROOT" "$REPO_ROOT" "$REPO_ROOT"
  } > "$core_plugin/rules/AGENTS.md"

  local agy_mode="$MODE"
  command -v cygpath >/dev/null 2>&1 && agy_mode="copy"
  cp "$REPO_ROOT/agents/reel-qa.md" "$core_plugin/agents/reel-qa.md"
  install_skills_flat "$core_plugin/skills" "core" "$agy_mode"
  echo "[OK] Plugin Antigravity (Core) pronto in $core_plugin"

  if [ "$TIER" = "all" ]; then
    local extra_plugin="$plugins_root/movieola-ai-extra"
    mkdir -p "$extra_plugin/skills" "$extra_plugin/assets"
    [ -f "$REPO_ROOT/assets/logo.png" ] && cp "$REPO_ROOT/assets/logo.png" "$extra_plugin/assets/logo.png"
    cat > "$extra_plugin/plugin.json" <<JSON
{
  "name": "movieola-ai-extra",
  "displayName": "Movieola AI — Extra Formats",
  "version": "1.0.0",
$logo_line
  "description": "Optional Movieola AI skills for special video formats and imports: audiograms, lower thirds, YouTube intro/outro, slideshows, Figma, style sampling, reverse video, and HyperFrames registry.",
  "author": {
    "name": "Drago Labs",
    "url": "https://github.com/dragolab"
  },
  "homepage": "https://github.com/dragolab/Movieola-AI",
  "repository": "https://github.com/dragolab/Movieola-AI",
  "suggestedPrompts": [
    "Crea un audiogramma verticale con waveform e sottotitoli sincronizzati",
    "Realizza un lower-third coordinato al brand per lo speaker",
    "Ricostruisci questo video di riferimento come progetto HyperFrames"
  ]
}
JSON
    local count=0
    for d in "$REPO_ROOT/skills/extra"/*; do
      [ -d "$d" ] || continue
      link_or_copy_dir "$d" "$extra_plugin/skills/$(basename "$d")" "$agy_mode"
      count=$((count + 1))
    done
    echo "[OK] Plugin Antigravity (Extra, $count skill) pronto in $extra_plugin"
  fi
}

install_claude() {
  install_skills_flat "$HOME/.claude/skills" "$TIER"
  mkdir -p "$HOME/.claude/agents"
  cp "$REPO_ROOT/agents/reel-qa.md" "$HOME/.claude/agents/reel-qa.md"
  echo "[OK] Agente reel-qa installato in $HOME/.claude/agents"
}

install_project() {
  [ -n "$PROJECT_DIR" ] || { echo "Errore: specifica --project-dir con --target project"; exit 1; }
  mkdir -p "$PROJECT_DIR/.agents"
  if [ "$TIER" = "all" ]; then
    cat > "$PROJECT_DIR/.agents/skills.json" <<JSON
{
  "entries": [
    { "path": "$REPO_ROOT/skills/core" },
    { "path": "$REPO_ROOT/skills/extra" }
  ]
}
JSON
  else
    cat > "$PROJECT_DIR/.agents/skills.json" <<JSON
{
  "entries": [
    { "path": "$REPO_ROOT/skills/core" }
  ]
}
JSON
  fi
  echo "[OK] Configurato $PROJECT_DIR/.agents/skills.json ($TIER)"

  if [ -n "$BRAND" ]; then
    [ -f "$REPO_ROOT/brands/$BRAND/brand.json" ] || { echo "Brand '$BRAND' non trovato"; exit 1; }
    cp "$REPO_ROOT/brands/$BRAND/brand.json" "$PROJECT_DIR/brand.json"
    echo "[OK] Copiato brand.json ('$BRAND') in $PROJECT_DIR"
  fi
}

run_target() {
  case "$1" in
    antigravity) install_antigravity ;;
    claude)      install_claude ;;
    codex)       install_skills_flat "$HOME/.codex/skills" "$TIER" ;;
    cursor)      install_skills_flat "$HOME/.cursor/skills" "$TIER" ;;
    gemini)      install_skills_flat "$HOME/.gemini/skills" "$TIER" ;;
    opencode)    install_skills_flat "$HOME/.config/opencode/skills" "$TIER" ;;
    project)     install_project ;;
    *) echo "Target sconosciuto: $1"; exit 1 ;;
  esac
}

if [ "$TARGET" = "all" ]; then
  for t in antigravity claude codex cursor gemini opencode; do
    run_target "$t"
  done
else
  run_target "$TARGET"
fi
