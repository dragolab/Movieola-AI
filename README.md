<p align="center">
  <img src="./assets/logo.png" alt="Movieola AI Logo" width="140" />
</p>

<h1 align="center">Movieola AI</h1>

<p align="center">
  <strong>Suite universale di AI Video Editing</strong> — skill categorizzate (<code>core</code> / <code>extra</code>), linee guida generali + profili per singolo brand, pipeline portatile FFmpeg / Ghost Editor / HyperFrames, QA automatico e compatibilità multi-harness.
</p>

<p align="center">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-00719C.svg" alt="License: Apache 2.0" /></a>
  <img src="https://img.shields.io/badge/Skills-13_Core_%2B_13_Extra-616E79.svg" alt="Skills: 13 Core + 13 Extra" />
  <img src="https://img.shields.io/badge/Harnesses-Antigravity_%7C_Claude_Code_%7C_Codex_%7C_Cursor_%7C_Gemini_%7C_OpenCode-2F363B.svg" alt="Multi-Harness" />
  <a href="https://github.com/dragolab/Movieola-Studio"><img src="https://img.shields.io/badge/Desktop_App-Movieola_Studio-0099CC.svg" alt="Movieola Studio Desktop App" /></a>
</p>

> **Cerchi l'app desktop visuale?** Scarica **[Movieola Studio](https://github.com/dragolab/Movieola-Studio)** — interfaccia grafica per Windows, macOS e Linux con timeline multi-traccia, modalità prompt rapida, Brand Studio, estrattore clip, FFmpeg/Python inclusi e installazione automatica in 1 clic di questo plugin.

---

## Cos'è Movieola AI

**Movieola AI** *(movie + moviola)* raccoglie in un unico pacchetto strutturato e riutilizzabile tutto ciò che serve per montare video tramite agenti AI in modo ripetibile, coerente col brand e verificato prima del render finale:

- **26 skill di montaggio video** divise in **`core`** (13 skill essenziali) ed **`extra`** (13 skill per formati speciali e import).
- **Linee guida a 2 livelli:** regole generali sempre valide (`guidelines/GENERAL.md` + `rules/AGENTS.md`) + profili personalizzabili per ogni cliente/brand (`brands/<brand>/GUIDELINES.md` + `brand.json`).
- **Pipeline portatile end-to-end:** script parametrizzati via `brand.json` (preparazione, pulizia audio DeepFilterNet + EQ/LUFS, polish HTML seek-safe per HyperFrames, watermark/sigla e validatore automatico pre-render `qa_video.py`).
- **Subagent dedicato di QA (`agents/video-qa.md`):** controlla trascrizione, safe zone multi-formato (`16:9`, `9:16`, `1:1`, `4:5`), assenza di parole inventate e contact sheet visivi prima del render definitivo.
- **Compatibilità universale multi-harness:** funziona su Antigravity, Claude Code, OpenAI Codex CLI, Cursor, Gemini CLI, OpenCode e qualsiasi harness compatibile con lo standard `AGENTS.md` / `SKILL.md`.
- **Updater dichiarativo (`skills-sources.json`):** aggiorna sia Movieola AI da GitHub sia le singole skill upstream dalle rispettive repository ufficiali senza sovrascrivere le tue skill custom.

---

## Struttura del repository

```text
Movieola-AI/
├── assets/
│   └── logo.png                    # Logo ufficiale trasparente (512x512)
├── AGENTS.md                       # Entrypoint universale (Codex, Antigravity, Cursor, OpenCode, Windsurf, Copilot)
├── CLAUDE.md                       # Entrypoint Claude Code
├── GEMINI.md                       # Entrypoint Gemini CLI / Antigravity
├── gemini-extension.json           # Manifest estensione Gemini CLI
├── .agents/skills.json             # Discovery nativa Antigravity (skills/core + skills/extra)
├── .claude-plugin/plugin.json      # Manifest plugin Claude Code
├── .cursor/rules/movieola-ai.mdc   # Regola sempre attiva per Cursor
├── rules/AGENTS.md                 # Regole operative sempre attive nel plugin
├── agents/video-qa.md              # Subagent dedicato al controllo qualità multi-formato
├── guidelines/
│   └── GENERAL.md                  # Linee guida generali di montaggio (valide per tutti i brand)
├── brands/
│   └── _template/                  # Template pronto per creare nuovi profili brand
│       ├── GUIDELINES.md
│       └── brand.json
├── skills/
│   ├── core/                       # 13 skill essenziali (workflow, reel, audio, motion, sottotitoli)
│   └── extra/                      # 13 skill extra (formati speciali, asset, import/reverse)
├── scripts/
│   ├── env.sh                      # Ambiente portatile + junction Windows senza spazi
│   ├── doctor.sh                   # Verifica rapida di tutte le dipendenze locali
│   ├── 1-prepara.sh                # Normalizzazione 9:16, Whisper, face tracking, autocut
│   ├── 2-audio.sh                  # DeepFilterNet + EQ/de-esser/compressor + -16 LUFS + A/B
│   ├── 3-anteprima.sh              # QA + build + polish HTML + contact sheet + preview 720p
│   ├── 4-finale.sh                 # QA + render 1080x1920 + logo/sigla + final-check.jpg
│   ├── polish_html.py              # Dissolvenze seek-safe, rimozione SFX/riquadri, sync sottotitoli
│   ├── post.sh                     # Overlay logo + sigla finale con crossfade e gain da brand.json
│   ├── contact.py                  # Generatore contact sheet 6x2 da approval.html
│   └── qa_video.py                 # Validatore automatico pre-render (con copia retrocompatibile qa_reel.py)
├── skills-sources.json             # Lockfile dichiarativo (self + 8 repository upstream)
├── install.ps1 / install.sh        # Installer universali multi-harness (Windows / macOS / Linux)
├── update.ps1 / update.sh          # Updater modulo principale + singole skill upstream
├── LICENSE                         # Apache License 2.0
└── NOTICE                          # Attribuzioni e licenze delle skill di terze parti
```

> **Privacy dei brand:** in `.gitignore` tutti i profili dentro `brands/*` sono esclusi automaticamente da Git, tranne `brands/_template/`. I profili dei tuoi clienti reali restano locali e privati.

---

## Catalogo Skill

### Core (`skills/core/` — 13 skill)

| Skill | Ruolo |
|---|---|
| `movieola-workflow` | Orchestratore end-to-end della pipeline Movieola AI (custom Drago Labs) |
| `ghost-editor` | Montaggio talking-head → reel verticale 9:16 (take, pause, zoom, sottotitoli, grafiche) |
| `hyperframes` | Motore HTML/GSAP → video, render contract e work loop |
| `hyperframes-cli` | Comandi CLI HyperFrames (scaffold, check frames, preview, render) |
| `ffmpeg-skill` | Montaggio locale FFmpeg (tagli, audio/LUFS, silenzi, sottotitoli, export 16:9 e 9:16) |
| `motion-doctrine` | Leggi di continuità del movimento e transizioni tra scene |
| `cut-the-curve` | Catalogo transizioni velocity-matched, waterfall entry e nudge curve |
| `seam-craft` | Correttezza di render sui seam (anti flash bianchi, crossfade puliti) |
| `captions-overlay` | Dottrina overlay sottotitoli su HyperFrames |
| `caption-animation` | Sottotitoli parola per parola sincronizzati da Whisper con safe area 9:16 |
| `kinetic-typography` | Animazioni tipografiche e title card editoriali |
| `short-form-video` | Grammatica hook → retention → loop e safe zone 9:16 |
| `shorts` | Estrazione automatica di clip verticali da video lunghi |

### Extra (`skills/extra/` — 13 skill)

| Skill | Uso tipico |
|---|---|
| `hyperframes-registry` | ~450 blocchi/componenti pronti (grafici, mappe, 3D, overlay, effetti) |
| `media-use` | Gestione e generazione media (musica, SFX, immagini, color grade, cutouts) |
| `lower-thirds` | Sottopancia / cartelli nome+ruolo in stile broadcast |
| `youtube-intro-outro` | Sigle intro 3–5 s e end-screen YouTube (ultimi 20 s in safe zone) |
| `audiogram` | Clip audio/podcast con waveform animata e sottotitoli sincronizzati |
| `slideshow` | Deck e presentazioni live con HyperFrames |
| `style-sampling` | Replicare uno stile video collaudato su un nuovo argomento |
| `reverse-any-video` | Ricostruire un video di riferimento come progetto HyperFrames editabile |
| `remotion-to-hyperframes` | Portare animazioni da Remotion, Lottie, Three.js, After Effects in HyperFrames |
| `figma` | Importare design, token e frame Figma dentro video HyperFrames |
| `changelog-video` | Video settimanali brandizzati da changelog Markdown |
| `countdown-video` | Timer e countdown frame-accurate |
| `oversized-cursor` | Animazioni cursore macOS per demo UI e video di lancio |

---

## Installazione (Multi-Harness)

Clona il repository nella tua cartella strumenti:

```bash
git clone https://github.com/dragolab/Movieola-AI.git
cd Movieola-AI
```

Poi esegui l'installer scegliendo il tuo harness (`-Tier core` per solo Core, `-Tier all` per Core + Extra):

| Harness | Cosa installa | Windows (PowerShell) | macOS / Linux / Git Bash |
|---|---|---|---|
| **Antigravity** | 2 plugin separati e attivabili singolarmente: `movieola-ai` (Core + regole + `reel-qa`) e `movieola-ai-extra` (Extra) | `.\install.ps1 -Target antigravity -Tier all` | `bash install.sh --target antigravity --tier all` |
| **Claude Code** | Skill in `~/.claude/skills` + subagent `reel-qa` in `~/.claude/agents` | `.\install.ps1 -Target claude -Tier all` | `bash install.sh --target claude --tier all` |
| **OpenAI Codex CLI** | Skill in `~/.codex/skills` | `.\install.ps1 -Target codex -Tier all` | `bash install.sh --target codex --tier all` |
| **Cursor** | Skill in `~/.cursor/skills` | `.\install.ps1 -Target cursor -Tier all` | `bash install.sh --target cursor --tier all` |
| **Gemini CLI** | Skill in `~/.gemini/skills` | `.\install.ps1 -Target gemini -Tier all` | `bash install.sh --target gemini --tier all` |
| **OpenCode** | Skill in `~/.config/opencode/skills` | `.\install.ps1 -Target opencode -Tier all` | `bash install.sh --target opencode --tier all` |
| **Tutti gli harness** | Installa su tutti i target globali sopra | `.\install.ps1 -Target all -Tier all` | `bash install.sh --target all --tier all` |
| **Singolo progetto video** | Scrive `.agents/skills.json` + copia `brand.json` nel workspace cliente | `.\install.ps1 -Target project -ProjectDir "<path>" -Brand <id>` | `bash install.sh --target project --project-dir "<path>" --brand <id>` |

> **Nota Windows / Antigravity:** per Antigravity su Windows l'installer copia automaticamente le cartelle skill (perché il loader plugin su Windows non attraversa le directory junction), mentre per gli altri harness usa junction leggere aggiornate in tempo reale (`-Mode link`).

---

## Come lavorare: separazione delle directory

Movieola AI separa nettamente gli **strumenti** dai **file video dei clienti**:

1. **`Movieola-AI/`** — la tua officina centrale (skill, script, linee guida generali, profili `brands/`). Non salvare qui video grezzi o render.
2. **Cartella cliente/progetto** (es. `Cliente X/Video/`) — contiene i video originali, `03 Progetti/` (o `projects/`), `02 Finali/` (o `finals/`) ed eventualmente un `brand.json` locale.
3. **Quando lavori con l'agente:** apri la cartella del cliente e chiedi *"monta questo video usando il brand `<nome>`"*. L'agente legge `guidelines/GENERAL.md` + `brands/<nome>/GUIDELINES.md` e lancia gli script di `Movieola-AI/scripts/` puntando `WORK_ROOT` alla cartella del cliente.

---

## Prerequisiti e controllo ambiente (`doctor.sh`)

Dipendenze locali richieste per la pipeline completa:
- **FFmpeg 6.1+ / FFprobe**
- **Python 3.10+** con `Pillow` (`PIL`) e `OpenCV` (`cv2`)
- **Node.js 18+** (per Ghost Editor `build.mjs` e HyperFrames)
- **Whisper** (es. `openai-whisper` / `faster-whisper`) e **DeepFilterNet** (opzionale per denoise voce)
- Su Windows: **Git Bash** (`"C:\Program Files\Git\bin\bash.exe" -l ...`)

Verifica tutto in un colpo solo:

```bash
bash scripts/doctor.sh
```

---

## Flussi di montaggio

### A. Video brevi verticali 9:16 (Reels / TikTok / Shorts — ≤ 2–3 min)

Usa la pipeline completa (`movieola-workflow` + Ghost Editor + HyperFrames):

```bash
# 1. Prepara 1080x1920 30fps, trascrive con Whisper, face-track e calcola pause
WORK_ROOT="/percorso/cartella-cliente" BRAND=mio-brand REEL=reel-01 \
  bash scripts/1-prepara.sh "01 Originali/video.mp4"

# 2. Pulizia voce (DeepFilterNet + EQ + -16 LUFS) e confronto A/B 15s
WORK_ROOT="/percorso/cartella-cliente" BRAND=mio-brand REEL=reel-01 \
  bash scripts/2-audio.sh

# 3. Correggi build/words.clean.json e scrivi reel.json, poi genera QA + contact sheet + anteprima 720p
WORK_ROOT="/percorso/cartella-cliente" BRAND=mio-brand REEL=reel-01 \
  bash scripts/3-anteprima.sh "Titolo breve"

# 4. Dopo controllo visivo su build/review-a.jpg e review-b.jpg, esporta il master 1080x1920 con logo e sigla
WORK_ROOT="/percorso/cartella-cliente" BRAND=mio-brand REEL=reel-01 \
  bash scripts/4-finale.sh "Titolo breve"
```

Puoi lanciare il validatore QA anche singolarmente:

```bash
python scripts/qa_reel.py "/percorso/progetto/reel.json" --brand "brands/<brand>/brand.json"
```

### B. Video lunghi 16:9 (YouTube / lezioni / interviste)

Non renderizzare video lunghi frame-by-frame via browser: usa le skill native della suite:
- **`ffmpeg-skill`** per tagli, rimozione silenzi, pulizia/loudness audio (`-14 LUFS`), sottotitoli SRT/ASS e compositing veloce.
- **`youtube-intro-outro` + `lower-thirds`** per generare con HyperFrames solo gli inserti grafici brevi (intro, sottopancia, end-screen) e montarli con FFmpeg.
- **`shorts`** per estrarre automaticamente clip verticali virali dal video lungo.

---

## Creare un nuovo profilo brand

1. Copia `brands/_template/` in `brands/<id-brand>/`.
2. Compila `brands/<id-brand>/GUIDELINES.md` (tono, regole editoriali, linguaggio grafico, registro decisioni).
3. Imposta colori, font, safe zone, parametri audio, logo e sigla in `brands/<id-brand>/brand.json`.
4. Passa `BRAND=<id-brand>` agli script (oppure copia `brand.json` nella cartella del progetto).

---

## Aggiornamento (modulo principale + skill upstream)

Tutte le sorgenti sono tracciate nel lockfile dichiarativo [`skills-sources.json`](./skills-sources.json):
- **`self`**: punta a `https://github.com/dragolab/Movieola-AI.git`.
- **`upstreams`**: le 8 repository GitHub ufficiali delle 25 skill di terze parti.
- **`customSkills`**: protegge `skills/core/movieola-workflow` da qualsiasi sovrascrittura.

```powershell
# Controlla quali aggiornamenti sono disponibili (~2s, sola lettura)
.\update.ps1 -Check

# Aggiorna Movieola AI dalla repo GitHub
.\update.ps1 -Self

# Aggiorna tutte le skill upstream dalle rispettive repo ufficiali
.\update.ps1 -Skills

# Aggiorna una singola skill o repo (es. ghost-editor, hyperframes, ffmpeg-skill)
.\update.ps1 -Skills -Filter ghost-editor

# Aggiorna tutto e ri-sincronizza i plugin su Antigravity
.\update.ps1 -All -SyncTarget antigravity
```

> Su macOS/Linux/Git Bash usa `bash update.sh --check`, `--self`, `--skills`, `--filter <nome>`, `--all --sync-target antigravity`.

---

## Note sugli ambienti locali esclusi

Per mantenere il repository leggero e portabile, gli ambienti macchina locali (`ghost-editor/.venv-df` per DeepFilterNet e `shorts/remotion/node_modules`) sono esclusi dal pacchetto. Se usi la skill `shorts` con Remotion, esegui `npm install` dentro `skills/core/shorts/remotion/`.

---

## Licenza e attribuzioni

- **Movieola AI** (workflow, linee guida, script, QA, installer, updater e logo) è rilasciato sotto licenza **[Apache License 2.0](./LICENSE)** — Copyright 2026 Drago Labs.
- Le skill di terze parti incluse mantengono le rispettive licenze open-source (MIT / Apache 2.0 / SIL OFL 1.1), elencate in **[NOTICE](./NOTICE)**.
