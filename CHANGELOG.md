# Changelog — Movieola AI

Schema: ogni modifica incrementa la beta (`beta-0.N` = semver `0.N.0-beta`).

## beta-0.3 — 2026-12-18
- `assemble_multiclip.py`: i valori di transizione sconosciuti (es. `"cut"`) vengono trattati come taglio netto invece che come dissolvenza, così la durata esportata resta quella della timeline.

## beta-0.2 — 2026-12-17
- Nuovo `scripts/captions_burn.py`: sottotitoli con stile (font inclusi Montserrat / Inter / Bangers, colori, contorno o riquadro, posizione, parole per riga, parola evidenziata o "pop") impressi con libass.
- `assemble_multiclip.py`: nuovo argomento `--captions <json>` per applicare i sottotitoli dopo il render della timeline NLE (usato dall'esportazione multi-formato di Movieola Studio).

## beta-0.1 — 2026-12-15
- Versione beta iniziale del pacchetto (`plugin.json`, `gemini-extension.json`).
- Script bash: `env.sh` definisce un interprete `python` portabile (python3 / `py -3`).
- Regole: `rules/AGENTS.md` e' la fonte unica delle regole non negoziabili (gli altri file rimandano li').
- QA: `qa_reel.py --plan` valida gli `edit-plan.json` multi-clip; `--strict-words` rende errori le parole non presenti nel transcript (usato da `4-finale.sh`).
- Skill `movieola-workflow`: trigger anche in italiano e sezione QA multi-clip. Brand `drago-labs`: rimosso l'URL segnaposto.
