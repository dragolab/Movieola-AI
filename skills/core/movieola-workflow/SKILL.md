---
name: movieola-workflow
description: >-
  Master orchestrator for universal AI-assisted video editing with Movieola AI. Use whenever the
  user asks to edit ANY video project — single clip or multi-clip (A-roll + B-roll + images +
  voiceover + music), spoken or silent/visual-only, automatic or free-prompt directed, in any
  aspect ratio (16:9, 9:16, 1:1, 4:5) — following general and per-brand guidelines.
  Triggers in Italian too: "monta questo video", "fai un reel", "crea uno spot", "taglia le pause",
  "aggiungi sottotitoli", "unisci queste clip", "montaggio con B-roll e musica", "preparami il video per Instagram/TikTok/YouTube".
---

# Movieola AI — Universal Video Editing Orchestrator

Use this skill to edit **any** video project — from a single talking-head clip to a multi-clip montage with B-roll, music, voiceover, and images — either **automatically** or following a **free-form user prompt**, while respecting general and per-brand guidelines.

## Before You Start (Mandatory)

1. **Read general guidelines:** `guidelines/GENERAL.md` (located in the Movieola AI repository root).
2. **Load the active brand profile:**
   - Check for a local `brand.json` / `LINEE GUIDA.md` in the user's project workspace first, OR load `brands/<brand>/GUIDELINES.md` and `brands/<brand>/brand.json` from Movieola AI (defaulting to `brands/_template/` if no custom brand is selected).
   - If the user has not specified a brand and multiple custom brands exist, ask which brand profile to apply.
3. **Inspect project inventory (single or multi-clip):**
   - Check `<projectDir>/project.json` (contains `assets[]` with `path`, `role` [`main` | `broll` | `intro` | `outro` | `music` | `voiceover` | `image`], `order`, `durationSec`, `hasAudio`, `note`) and `<projectDir>/media/`.
   - Never assume a project has only one file (`raw.mp4`) or that it contains speech.
4. **Check environment health** (first run on a machine):
   ```bash
   bash "<MOVIEOLA_ROOT>/scripts/doctor.sh"
   ```
   On Windows, run bash scripts via Git Bash: `"C:\Program Files\Git\bin\bash.exe" -l "<script>"`.

## Routing to Specialist Skills

Load specialist skills on demand according to the project type and user prompt:
- **Multi-clip assembly, B-roll cutaways, silent/visual spots, music mixing, EDL plans:** `scripts/assemble_multiclip.py` + `ffmpeg-skill`
- **Talking-head vertical reels (single-clip caption & motion beat workflow):** `ghost-editor` + `short-form-video` + `caption-animation`
- **HTML/GSAP motion graphics, title cards & scene transitions:** `hyperframes`, `hyperframes-cli`, `motion-doctrine`, `cut-the-curve`, `seam-craft`, `captions-overlay`, `kinetic-typography`
- **Extracting viral/highlight clips from longform videos:** `shorts`
- **Special formats (Extra tier):** `hyperframes-registry`, `media-use`, `lower-thirds`, `youtube-intro-outro`, `audiogram`, `slideshow`, `style-sampling`, `reverse-any-video`, `remotion-to-hyperframes`, `figma`, `changelog-video`, `countdown-video`, `oversized-cursor`

---

## Mode A — Universal Multi-Clip & Free-Prompt Editing (All Conditions)

Use this workflow whenever a project contains **multiple clips** (A-roll + B-roll, multi-cam, images, voiceover, music), is **visual / silent (0 spoken words)**, or follows a **custom free-form prompt** in any aspect ratio (`16:9`, `9:16`, `1:1`, `4:5`, `auto`).

### Option 1: Automatic Multi-Clip Assembly (Zero Manual EDL)
```bash
python "<MOVIEOLA_ROOT>/scripts/assemble_multiclip.py" \
  --project "<projectDir>" \
  --mode auto \
  --orientation auto \
  --pacing balanced \
  --transition cut \
  --brand "<MOVIEOLA_ROOT>/brands/<brand>/brand.json" \
  --quality preview \
  --title "<Output Name>"
```
- `--mode auto`: if both `main` and `broll` assets exist in `project.json`, automatically builds an **A-roll + B-roll cutaway** edit keeping the main audio continuous; otherwise assembles `intro` → `main`/`broll`/`image` → `outro` with balanced pacing, audio normalization (`-14 LUFS`), music auto-ducking (`-18 dB` under speech, `-8 dB` on visual-only), and renders `build/review-multiclip.jpg`.
- `--inputs <file1> <file2> ...` can also be passed directly without a `project.json`.
- `--target-duration <sec>` proportionally trims clips to hit an exact target length (e.g., 30s or 45s spot).

### Option 2: Free-Prompt AI-Directed Editing (`edit-plan.json`)
When the user gives a free-form creative prompt (e.g., *"Monta queste 8 clip in 40s 16:9 dinamici, apri con i 3s migliori della clip 4, usa la clip 1 come parlato, copri con i B-roll e aggiungi la musica"*):
1. Inspect every clip (`ffprobe`, contact sheets, and `words.clean.json` for spoken clips).
2. Author `<projectDir>/build/edit-plan.json`:
   ```json
   {
     "orientation": "16:9",
     "transition": "cut",
     "music": "<optional-music-path>",
     "voiceover": "<optional-voiceover-path>",
     "segments": [
       { "source": "<abs-path-clip-4>", "start": 2.0, "end": 5.0, "mute": true },
       { "source": "<abs-path-clip-1>", "start": 0.5, "end": 18.2, "mute": false },
       { "source": "<abs-path-broll-2>", "start": 1.0, "end": 4.2, "mute": true }
     ]
   }
   ```
3. Execute the plan cleanly:
   ```bash
   python "<MOVIEOLA_ROOT>/scripts/assemble_multiclip.py" \
     --project "<projectDir>" \
     --plan "<projectDir>/build/edit-plan.json" \
     --brand "<MOVIEOLA_ROOT>/brands/<brand>/brand.json" \
     --quality preview \
     --title "<Output Name>"
   ```
4. Inspect `build/review-multiclip.jpg` visually; when approved, re-run with `--quality final --apply-bug` (or layer HyperFrames titles/captions on top if requested).

---

## Mode B — Talking-Head Caption & Motion Pipeline (Spoken Single/Primary Clip)

Set `WORK_ROOT`, `BRAND`, and `REEL` before invoking scripts. Every processing step is **modular and opt-in** via env flags (`OPT_NO_SPEECH`, `OPT_TRANSCRIBE`, `OPT_FACETRACK`, `OPT_AUTOCUT`, `OPT_SHEET`, `OPT_NORMALIZE`):

### Step 1 — Modular Prepare
```bash
WORK_ROOT="<project-root>" BRAND="<brand-id>" REEL="<project-id>" \
  OPT_TRANSCRIBE=1 OPT_AUTOCUT=1 OPT_FACETRACK=1 OPT_NORMALIZE=1 OPT_SHEET=1 \
  bash "<MOVIEOLA_ROOT>/scripts/1-prepara.sh" "<video1>" [video2 ...]
```
- Handles single or multiple input files, writes `build/media-inventory.json`, and gracefully marks silent/0-word videos with `"noSpeech": true` without failing.

### Step 2 — Optional Voice Cleanup & A/B Check
```bash
WORK_ROOT="<project-root>" BRAND="<brand-id>" REEL="<project-id>" \
  bash "<MOVIEOLA_ROOT>/scripts/2-audio.sh"
```
- Only run when the user wants speech noise reduction / EQ (`DeepFilterNet` + brand EQ + `-16 LUFS` + `audio-prima.m4a` vs `audio-dopo.m4a`). Skip for silent/music-only videos.

### Step 3 — Clean Transcript (if spoken) & Author `reel.json`
1. If speech exists, create `build/words.clean.json` from `build/words.whisper.json` (fix apostrophes, proper nouns, domain terms).
2. Author `reel.json` obeying `guidelines/GENERAL.md` and `brands/<brand>/GUIDELINES.md`:
   - Never invent spoken quotes; zero em-dashes (`—`); respect safe zones; never cut mid-word.

### Step 4 — Automated QA + Preview Render
```bash
WORK_ROOT="<project-root>" BRAND="<brand-id>" REEL="<project-id>" \
  bash "<MOVIEOLA_ROOT>/scripts/3-anteprima.sh" "<Short Title>"
```
- Runs `scripts/qa_reel.py` (supports both spoken and `noSpeech` visual projects) and renders `build/review-a.jpg` / `build/review-b.jpg`. Always visually inspect frames before final delivery.

### Step 5 — Final Delivery (after user approval)
```bash
WORK_ROOT="<project-root>" BRAND="<brand-id>" REEL="<project-id>" \
  bash "<MOVIEOLA_ROOT>/scripts/4-finale.sh" "<Short Title>"
```

## Multi-Clip QA (before `--quality final`)
```bash
python "<MOVIEOLA_ROOT>/scripts/qa_reel.py" --plan "<projectDir>/build/edit-plan.json" --brand "<MOVIEOLA_ROOT>/brands/<brand>/brand.json"
```
Validates sources (exist, supported type), segment ranges, orientation/transition values and the presence of `music` / `voiceover` files. Fix every `[FAIL]` before the final render.

## Updating Brand Memory
Whenever the user gives a new persistent preference (e.g. font size, pacing, music level, safe-zone tweak), update both `brands/<brand>/GUIDELINES.md` (with dated decision log) and `brands/<brand>/brand.json`.
