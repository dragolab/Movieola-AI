#!/usr/bin/env bash
# Movieola AI — Updater unificato per macOS, Linux e Git Bash.
# Esempi:
#   bash update.sh --check
#   bash update.sh --self
#   bash update.sh --skills
#   bash update.sh --skills --filter ghost-editor
#   bash update.sh --all --sync-target antigravity
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCES_PATH="$REPO_ROOT/skills-sources.json"

MODE_CHECK=0
MODE_SELF=0
MODE_SKILLS=0
FILTER=""
SYNC_TARGET=""
TIER="all"
FORCE=0

while [ $# -gt 0 ]; do
  case "$1" in
    --check) MODE_CHECK=1; shift ;;
    --self) MODE_SELF=1; shift ;;
    --skills) MODE_SKILLS=1; shift ;;
    --all) MODE_SELF=1; MODE_SKILLS=1; shift ;;
    --filter) FILTER="$2"; shift 2 ;;
    --sync-target) SYNC_TARGET="$2"; shift 2 ;;
    --tier) TIER="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    -h|--help)
      echo "Uso: bash update.sh [--check | --self | --skills | --all] [--filter NAME] [--sync-target TARGET] [--tier core|all] [--force]"
      exit 0
      ;;
    *) echo "Opzione sconosciuta: $1"; exit 1 ;;
  esac
done

if [ "$MODE_CHECK" -eq 0 ] && [ "$MODE_SELF" -eq 0 ] && [ "$MODE_SKILLS" -eq 0 ]; then
  MODE_CHECK=1
fi

python - "$REPO_ROOT" "$SOURCES_PATH" "$MODE_CHECK" "$MODE_SELF" "$MODE_SKILLS" "$FILTER" "$FORCE" <<'PY'
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile

repo_root, sources_path, check_s, self_s, skills_s, filt, force_s = sys.argv[1:8]
dry_run = check_s == "1"
do_self = dry_run or self_s == "1"
do_skills = dry_run or skills_s == "1"
force = force_s == "1"

with open(sources_path, encoding="utf-8") as f:
    manifest = json.load(f)


def run_git(args, cwd=None):
    return subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)


def remote_head_short(repo_url, branch):
    if not repo_url:
        return None
    r = run_git(["ls-remote", repo_url, f"refs/heads/{branch}"])
    out = r.stdout.strip()
    if r.returncode != 0 or not out:
        r = run_git(["ls-remote", repo_url, "HEAD"])
        out = r.stdout.strip()
    if r.returncode != 0 or not out:
        return None
    return out.splitlines()[0].split()[0][:7]


def resolve_skill_dir(clone_dir, src_rel, name):
    if not src_rel or src_rel == ".":
        return clone_dir
    cand = os.path.join(clone_dir, src_rel)
    if os.path.isfile(os.path.join(cand, "SKILL.md")):
        return cand
    alt = os.path.join(clone_dir, name)
    if os.path.isfile(os.path.join(alt, "SKILL.md")):
        return alt
    for root, _, files in os.walk(clone_dir):
        if "SKILL.md" in files and os.path.basename(root) == name:
            return root
    return None


def sync_dir(src, dst, excludes):
    ex_set = set(excludes)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=lambda d, names: [n for n in names if n in ex_set])


if do_self:
    print("\n=== Movieola AI (Modulo Principale) ===")
    self_cfg = manifest.get("self", {})
    remote_name = self_cfg.get("remote") or "origin"
    branch = self_cfg.get("branch") or "main"
    repo_url = self_cfg.get("repo") or ""
    if not os.path.isdir(os.path.join(repo_root, ".git")):
        print("[INFO] Questa cartella non e' ancora un repository Git.")
        print("       Imposta 'self.repo' in skills-sources.json e collega il remote con 'git init && git remote add origin <URL>'.")
    else:
        if not repo_url:
            r = run_git(["remote", "get-url", remote_name], cwd=repo_root)
            repo_url = r.stdout.strip() if r.returncode == 0 else ""
        if not repo_url:
            print(f"[WARN] Nessun remote '{remote_name}' configurato e 'self.repo' vuoto.")
        else:
            local_sha = run_git(["rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip()
            rem_sha = remote_head_short(repo_url, branch)
            if not rem_sha:
                print(f"[WARN] Impossibile raggiungere {repo_url} ({branch}).")
            elif local_sha == rem_sha:
                print(f"[OK]   Movieola AI gia' aggiornato ({local_sha}).")
            else:
                print(f"[UPD]  Movieola AI: {local_sha} -> {rem_sha} ({repo_url})")
                if not dry_run:
                    dirty = run_git(["status", "--porcelain"], cwd=repo_root).stdout.strip()
                    if dirty and not force:
                        print("[SKIP] Modifiche locali non committate: fai commit/stash o usa --force.")
                    else:
                        subprocess.check_call(["git", "fetch", remote_name, branch], cwd=repo_root)
                        subprocess.check_call(["git", "pull", "--ff-only", remote_name, branch], cwd=repo_root)
                        print(f"[OK]   Movieola AI aggiornato a {rem_sha}.")

if do_skills:
    print("\n=== Skill Upstream (skills-sources.json) ===")
    default_ex = manifest.get("defaultExclude", [])
    today = datetime.date.today().isoformat()
    changed = False

    for up in manifest.get("upstreams", []):
        skills = up.get("skills", [])
        if filt:
            if filt.lower() not in up["id"].lower():
                skills = [s for s in skills if filt.lower() in s["name"].lower()]
        if not skills:
            continue

        rem_sha = remote_head_short(up["repo"], up.get("branch", "main"))
        if not rem_sha:
            print(f"[WARN] {up['id']}: impossibile contattare {up['repo']}")
            continue

        local_sha = up.get("lastCommit") or "(non tracciato)"
        if up.get("lastCommit") == rem_sha and not force:
            print(f"[OK]   {up['id']} ({len(skills)} skill) gia' aggiornato ({rem_sha})")
            continue

        print(f"[UPD]  {up['id']} ({len(skills)} skill): {local_sha} -> {rem_sha}")
        if dry_run:
            continue

        tmp = tempfile.mkdtemp(prefix=f"movieola-upd-{up['id']}-")
        try:
            res = run_git(["clone", "--depth", "1", "--branch", up.get("branch", "main"), up["repo"], tmp])
            if res.returncode != 0:
                subprocess.check_call(["git", "clone", "--depth", "1", up["repo"], tmp])
            excl = up.get("exclude", default_ex)
            for sk in skills:
                src_dir = resolve_skill_dir(tmp, sk.get("source", "."), sk["name"])
                if not src_dir:
                    print(f"  [WARN] {sk['name']}: sorgente '{sk.get('source')}' non trovata, saltata.")
                    continue
                dst_dir = os.path.join(repo_root, sk["target"])
                sync_dir(src_dir, dst_dir, excl)
                print(f"  [SYNC] {sk['name']} -> {sk['target']}")
            up["lastCommit"] = rem_sha
            up["updatedAt"] = today
            changed = True
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    if changed and not dry_run:
        with open(sources_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print("\n[OK] Aggiornato lockfile skills-sources.json.")
PY

if [ "$MODE_CHECK" -eq 0 ] && [ -n "$SYNC_TARGET" ]; then
  echo ""
  echo "=== Re-sync harness ($SYNC_TARGET) ==="
  bash "$REPO_ROOT/install.sh" --target "$SYNC_TARGET" --tier "$TIER"
fi
