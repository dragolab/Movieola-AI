# Movieola AI — Universal Agent Instructions

This repository is **Movieola AI**, a cross-harness AI video editing suite (`skills/`, `guidelines/`, `brands/`, `scripts/`, `agents/`).

## Mandatory Reading Order Before Editing Any Video

1. Read general rules: `rules/AGENTS.md` and `guidelines/GENERAL.md`.
2. Load the active brand profile (`brands/<brand>/GUIDELINES.md` + `brands/<brand>/brand.json`, or a local `brand.json` / `LINEE GUIDA.md` in the target video workspace). Brand rules always override general rules on conflict.
3. Activate `skills/core/movieola-workflow/SKILL.md` to orchestrate the pipeline, and load specialist skills on demand:
   - **Core (`skills/core/`):** `movieola-workflow`, `ghost-editor`, `hyperframes`, `hyperframes-cli`, `ffmpeg-skill`, `motion-doctrine`, `cut-the-curve`, `seam-craft`, `captions-overlay`, `caption-animation`, `kinetic-typography`, `short-form-video`, `shorts`.
   - **Extra (`skills/extra/`):** `hyperframes-registry`, `media-use`, `lower-thirds`, `youtube-intro-outro`, `audiogram`, `slideshow`, `style-sampling`, `reverse-any-video`, `remotion-to-hyperframes`, `figma`, `changelog-video`, `countdown-video`, `oversized-cursor`.

## Non-Negotiable Editing Rules

The single source of truth for the non-negotiable rules (spoken fidelity, face protection, em-dash policy, 9:16 safe zone, QA before final render) is **`rules/AGENTS.md` section 2**. Do not copy those rules elsewhere: link to that file. Brand profiles may override defaults (for example `qa.forbidEmDash`, `delivery.safeZone`).
