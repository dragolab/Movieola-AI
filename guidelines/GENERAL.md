# Movieola AI — Linee Guida Generali di Montaggio Video

> Documento di riferimento **universale valido per tutti i progetti** montati con Movieola AI — singoli o multi-clip, parlati o puramente visivi, in qualsiasi formato (`16:9`, `9:16`, `1:1`, `4:5`) — indipendentemente dal brand o dall'harness AI utilizzato (Antigravity, Claude Code, Codex, Cursor, Gemini CLI, OpenCode).
>
> **Regola di precedenza:** in caso di conflitto tra questo documento e il profilo di un brand (`brands/<brand>/GUIDELINES.md` + `brand.json`), **vince sempre il profilo del brand**.

---

## 1. Principi non negoziabili (sempre validi; elenco operativo in `rules/AGENTS.md`)

1. **Fedeltà ai contenuti:** nei video parlati, sottotitoli e grafiche devono riflettere fedelmente ciò che viene detto senza inventare cifre, citazioni o URL non autorizzati dal brand. Nei video visivi / senza parlato (spot, B-roll, demo, montaggi musicali), usare solo titoli e didascalie coerenti con il brief o il prompt dell'utente.
2. **Mai coprire il viso:** sottotitoli, sottopancia e grafiche parziali non devono sovrapporsi al volto di chi parla, né alterare i toni della pelle con filtri aggressivi.
3. **Niente parole tagliate o saltate:** nei video parlati, ogni taglio di pausa deve avvenire sui tempi reali delle parole (dal transcript Whisper), mai a metà parola e mai lasciando buchi di sottotitoli nei rientri dalle schermate grafiche.
4. **Pulizia tipografica:** evitare trattini lunghi (`—`) nei testi su schermo (default; il brand può disattivare con `qa.forbidEmDash`), spezzare parole lunghe che rischiano di uscire dai margini, mantenere dimensioni leggibili su ogni schermo.
5. **Controllo prima del render finale:** generare sempre prima un'anteprima leggera + contact sheet (`review-a.jpg`, `review-b.jpg` o `review-multiclip.jpg`) e verificare la qualità prima del render definitivo.

---

## 2. Supporto Universale Multi-Clip & Regia Libera

Movieola AI supporta qualsiasi progetto in ogni condizione:
- **Singolo video parlato** (monologo, tutorial, intervista, reel)
- **Singolo video visivo / senza parlato** (B-roll, spot prodotto, screen recording muto)
- **Progetti multi-clip (`project.json` + `media/`):** N video principali (`main`), clip di copertura (`broll`), immagini (`image`), `intro`, `outro`, `voiceover` e tracce `music` nello stesso progetto.
- **Montaggio automatico** (`scripts/assemble_multiclip.py --mode auto`) **oppure guidato da prompt libero** (`--plan build/edit-plan.json`).
- **Elaborazione modulare:** non forzare mai trascrizione, pulizia voce o taglio pause quando il video è visivo/musicale o l'utente ha disattivato quelle opzioni.

---

## 3. Formati e Safe Zone

### Orizzontale 16:9 (YouTube / Corsi / Spot / Web)
- **Risoluzione e codec:** `1920×1080` (o `3840×2160` se sorgente 4K), `30 fps`, H.264 (`yuv420p`, `+faststart`) + AAC `48 kHz` `256 kbps`.
- Per intro/outro YouTube caricare `youtube-intro-outro` (safe zone end-screen negli ultimi 20 s).

### Verticale 9:16 (Reels, TikTok, Shorts)
- **Risoluzione e codec:** `1080×1920`, `30 fps`, H.264 (`yuv420p`, `high`, `+faststart`) + AAC `48 kHz` `256 kbps`.
- **Safe zone verticale:** mantenere testi importanti, sottotitoli e grafiche chiave tra **`y = 220`** e **`y = 1440`** (evitando UI in alto, caption/pulsanti in basso e colonna pulsanti a destra).

### Quadrato 1:1 & Feed 4:5 (Social / Audiogrammi / Promo)
- **Risoluzione:** `1080×1080` (`1:1`) o `1080×1350` (`4:5`), `30 fps`, margini interni almeno `72 px`.

---

## 4. Catena Audio Standard

1. **Riduzione rumore voce (opzionale, solo su parlato):** DeepFilterNet (attenuazione massima `20 dB`) + EQ calibrata (`highpass 80 Hz`, `+1.5 dB @ 220 Hz`, `-1.5 dB @ 450 Hz`, `+2 dB @ 3.2 kHz`, de-esser `0.3`, compressore `2.5:1`).
2. **Loudness target:**
   - Voce in lavorazione: **`-16 LUFS`** (`TP <= -1.5 dBTP`)
   - Master finale: **`-14 / -13 LUFS`** (`TP <= -1.0 dBTP`)
3. **Musica multi-clip:** auto-ducking a `-18 dB` sotto il parlato/voiceover e `-8 dB` nei montaggi puramente visivi, sempre con fade-out morbido negli ultimi `1.3 s`.
4. **Confronto A/B:** sui video con pulizia voce generare `audio-prima.m4a` vs `audio-dopo.m4a`.

---

## 5. Ritmo di Montaggio, B-roll e Sottotitoli

- **A-roll + B-roll:** mantenere l'audio del parlato continuo mentre i tagli visivi B-roll/immagini coprono i passaggi descrittivi (`assemble_multiclip.py --mode broll-overlay` o piano `edit-plan.json`).
- **Immagini fisse:** animare sempre con lento Ken Burns zoom (`100% -> 112%`) per evitare fotogrammi statici.
- **Sottotitoli (solo se parlati o richiesti):** sincronizzati da Whisper con correzione manuale di apostrofi, nomi propri e termini tecnici; gruppi compatti (max 3 parole, ~22 caratteri per riga) dentro safe zone.
- **Transizioni HyperFrames seek-safe:** non animare `opacity` direttamente su `.clip`; usare `<div id="bN-fade">` interno + `polish_html.py`.

---

## 6. Gestione Tecnica Multipiattaforma

- **Percorsi con spazi su Windows:** `scripts/env.sh` crea automaticamente una junction pulita (`$HOME/reels/<REEL>`) quando serve.
- **Niente percorsi hardcoded:** usare `MOVIEOLA_ROOT`, `BRAND_DIR`, `WORK_ROOT` e `brand.json`.

---

## 7. Checklist di Qualità (Pre-Consegna)

- [ ] Controllo automatico (`qa_reel.py` se presente `reel.json`) e ispezione visiva dei contact sheet (`review-a.jpg`, `review-b.jpg`, `review-multiclip.jpg`)
- [ ] Zero trattini lunghi (`—`), testi corretti e leggibili dentro safe zone
- [ ] Nessuna sovrapposizione sul viso, zero fotogrammi neri o stacchi audio bruschi
- [ ] Audio normalizzato (`-14 LUFS`), musica bilanciata senza coprire la voce
- [ ] File finale e anteprima salvati nella cartella di output del progetto
