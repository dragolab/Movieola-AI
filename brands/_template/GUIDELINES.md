# Linee guida — <Nome Brand / Cliente>

> Profilo brand per Movieola AI. Estende e, dove necessario, sovrascrive `guidelines/GENERAL.md`.
> **Da leggere prima di ogni montaggio per questo brand.**
>
> Ultimo aggiornamento: YYYY-MM-DD · Primo video di riferimento: `<percorso>`

---

## 1. Chi parla e a chi

- **Chi:** <Nome, ruolo, azienda/studio, sito ufficiale>
- **Pubblico:** <Target principale>
- **Tono di voce:** <es. autorevole, amichevole, tecnico, divulgativo>
- **Formato tipico:** <es. monologo in camera 9:16, 45–90 s>

## 2. Regole specifiche del brand

1. <Regola 1 — es. eccezioni URL o disclaimer obbligatori>
2. <Regola 2 — es. stile visivo vietato/consentito>
3. <Regola 3 — es. vincoli su musica/SFX>

## 3. Identità visiva e asset

> I valori machine-readable (colori, font, safe zone, parametri sigla/logo) sono definiti in `brand.json`.

| Elemento | Valore |
|---|---|
| Colore primario | `#000000` |
| Colore accento | `#D4AF37` |
| Sfondo chiaro | `#F5F5F5` |
| Testo scuro | `#111111` |
| Colore avvertimento | `#991B1B` |
| Font titoli | `<Serif / Display>` |
| Font testi e sottotitoli | `<Sans>` |

**Cartella asset del brand:** configurare `assets.dir` in `brand.json` (o variabile d'ambiente `BRAND_ASSETS`).

## 4. Audio, musica e sigla

- **Musica:** <nessuna / traccia specifica / livello dB>
- **SFX:** <disabilitati / solo transizioni / profilo>
- **Sigla finale:** <file, offset iniziale, durata, guadagno dB, dissolvenza>

## 5. Linguaggio grafico (schermate ricorrenti)

| Momento | Trattamento visivo |
|---|---|
| **Apertura (gancio)** | <es. sfondo primario, font display, parola chiave in accento> |
| **Concetto chiave** | <es. card a tutto schermo, testo centrato> |
| **Avvertimento / enfasi** | <es. sfondo rosso/contrasto breve 1–2 s> |
| **Call to action / chiusura** | <es. sfondo chiaro + URL + sigla> |

## 6. Registro delle decisioni

| Data | Decisione |
|---|---|
| YYYY-MM-DD | Creazione profilo brand iniziale. |
