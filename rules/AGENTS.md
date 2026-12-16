# Movieola AI — Regole Operative Sempre Attive

Queste regole si applicano a ogni sessione di montaggio video con Movieola AI (singolo video o multi-clip, parlato o visivo/senza parlato, automatico o con prompt libero, in qualsiasi formato).

## 1. Gerarchia delle istruzioni
Prima di montare o modificare qualsiasi video:
1. Leggi le linee guida generali: `guidelines/GENERAL.md`.
2. Identifica il brand del progetto e leggi `brands/<brand>/GUIDELINES.md` e `brands/<brand>/brand.json` (oppure il `LINEE GUIDA.md` / `brand.json` locale del progetto, se presente).
3. In caso di conflitto, **le regole del brand prevalgono sempre** su quelle generali.

## 2. Regole non negoziabili (fonte unica: gli altri file rimandano qui)
- **Universale (multi-clip + visivo/parlato):** controlla sempre `project.json` e `media/` per vedere tutte le clip del progetto (`main`, `broll`, `intro`, `outro`, `music`, `voiceover`, `image`). Non assumere mai che ci sia un solo file o che esista una traccia parlata.
- **Fedeltà ai contenuti:** nei video parlati non inventare frasi, cifre, citazioni o URL non autorizzati dal brand. Nei video visivi/senza parlato segui fedelmente il prompt dell'utente e le linee guida del brand.
- **Mai coprire il viso:** sottotitoli e grafiche non devono sovrapporsi al volto del parlante.
- **Zero trattini lunghi (`—`):** di default non usare mai `—` nei testi su schermo o nei sottotitoli (il brand può cambiare la regola con `qa.forbidEmDash` in `brand.json`).
- **Safe zone:** per video verticali `9:16` mantieni testi e sottotitoli tra `y = 220` e `y = 1440`; per `16:9`, `1:1` e `4:5` rispetta margini puliti senza tagli ai bordi.
- **Mai tagliare a metà parola:** nei video parlati verifica sempre i tempi su `words.clean.json` / `words.whisper.json`.

## 3. Flusso obbligatorio
1. Usa la skill `movieola-workflow` per orchestrare sia montaggi multi-clip / prompt libero (`scripts/assemble_multiclip.py`, `edit-plan.json`) sia montaggi parlati con sottotitoli/motion (`1-prepara.sh`–`4-finale.sh`).
2. Carica le skill specialistiche pertinenti da `skills/core/` (e `skills/extra/` solo per formati dedicati).
3. Prima del render finale, esegui sempre i controlli (`scripts/qa_video.py` se presente `reel.json` e subagent `video-qa`) e ispeziona i contact sheet (`review-a.jpg`, `review-b.jpg` o `review-multiclip.jpg`).
4. Aggiorna il registro delle decisioni nel profilo del brand ogni volta che l'utente esprime una nuova preferenza ricorrente.
