#!/usr/bin/env python3
"""Movieola AI — Validatore automatico pre-render per reel.json.

Verifica programmaticamente le regole di GENERAL.md e brand.json prima del render:
- Zero trattini lunghi (—) nei testi su schermo, titoli e sottotitoli
- Safe zone verticale 9:16 (captions.y e beats[*].y dentro delivery.safeZone)
- Dimensione minima font e numero massimo di parole per riga nelle card grafiche
- Percentuale minima di visibilita' del viso (takes vs full-screen beats)
- Ordinamento e validita' dei takes e dei timestamps dei beats
- Confronto testi dei beats contro la trascrizione (words.clean.json / words.whisper.json)
  per segnalare possibili parole inventate non presenti nel parlato
"""
import argparse
import json
import os
import re
import sys
import unicodedata


def norm_word(token):
    token = token.replace("*", "").replace("’", "'").strip().lower()
    token = unicodedata.normalize("NFKD", token)
    token = "".join(c for c in token if not unicodedata.combining(c))
    token = re.sub(r"[^\w'.-]+", "", token)
    return token.strip(".-'")


def extract_words(text):
    cleaned = text.replace("|", " ").replace("·", " ").replace("*", " ")
    out = []
    for raw in cleaned.split():
        w = norm_word(raw)
        if w:
            out.append(w)
    return out


def collect_transcript_words(words_path):
    if not words_path or not os.path.isfile(words_path):
        return None
    with open(words_path, encoding="utf-8") as f:
        data = json.load(f)

    tokens = set()
    items = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        if isinstance(data.get("text"), str):
            items.append(data["text"])
        if isinstance(data.get("words"), list):
            items.extend(data["words"])
        for seg in data.get("segments", []):
            if isinstance(seg, dict):
                if isinstance(seg.get("text"), str):
                    items.append(seg["text"])
                if isinstance(seg.get("words"), list):
                    items.extend(seg["words"])

    for item in items:
        if isinstance(item, dict):
            w = item.get("word") or item.get("text") or item.get("w") or ""
        elif isinstance(item, str):
            w = item
        else:
            continue
        for sub in extract_words(w):
            tokens.add(sub)
            for part in sub.split("'"):
                if part:
                    tokens.add(part)
    return tokens


MEDIA_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg",
              ".jpg", ".jpeg", ".png", ".webp"}


def check_plan(plan_path, brand):
    """Valida un edit-plan.json (montaggio multi-clip / regia libera). Ritorna (errors, warnings)."""
    errors, warnings = [], []
    try:
        with open(plan_path, encoding="utf-8") as f:
            plan = json.load(f)
    except Exception as exc:  # JSON non valido o file mancante
        return [f"edit-plan non leggibile: {exc}"], warnings

    if plan.get("orientation", "auto") not in ("auto", "16:9", "9:16", "1:1", "4:5"):
        errors.append(f"orientation non valida: {plan.get('orientation')!r}")
    if plan.get("transition", "cut") not in ("cut", "fade"):
        errors.append(f"transition non valida: {plan.get('transition')!r}")
    for key in ("music", "voiceover"):
        val = plan.get(key)
        if val and not os.path.isfile(val):
            errors.append(f"{key} non trovato: {val}")

    segments = plan.get("segments")
    if not isinstance(segments, list) or not segments:
        errors.append("segments mancante o vuoto.")
        return errors, warnings

    total = 0.0
    for i, seg in enumerate(segments):
        src = seg.get("source", "")
        if not src or not os.path.isfile(src):
            errors.append(f"segments[{i}].source non trovato: {src!r}")
        elif os.path.splitext(src)[1].lower() not in MEDIA_EXTS:
            errors.append(f"segments[{i}].source tipo non supportato: {src!r}")
        try:
            a, b = float(seg.get("start", 0)), float(seg.get("end", 0))
        except (TypeError, ValueError):
            errors.append(f"segments[{i}] start/end non numerici.")
            continue
        if b <= a or a < 0:
            errors.append(f"segments[{i}] intervallo non valido (start={a}, end={b}).")
        else:
            total += b - a
    target = brand.get("delivery", {}).get("maxDurationSec")
    if target and total > float(target):
        warnings.append(f"Durata totale {total:.1f}s oltre il massimo del brand ({target}s).")
    print(f"Segmenti: {len(segments)} | Durata totale stimata: {total:.1f}s")
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description="Movieola AI pre-render QA validator")
    parser.add_argument("reel_json", nargs="?", default=None, help="Percorso di reel.json")
    parser.add_argument("--plan", default=None, help="Valida un edit-plan.json (multi-clip) invece di reel.json")
    parser.add_argument("--strict-words", action="store_true",
                        help="Le parole dei beats non trovate nel transcript diventano errori (consegna finale)")
    parser.add_argument("--brand", default=None, help="Percorso di brand.json")
    parser.add_argument("--words", default=None, help="Percorso override per words.json")
    parser.add_argument("--strict", action="store_true", help="Fallisce anche sui warning")
    args = parser.parse_args()

    brand = {}
    if args.brand and os.path.isfile(args.brand):
        with open(args.brand, encoding="utf-8") as f:
            brand = json.load(f)

    if args.plan:
        print("=== Movieola AI QA Report (edit-plan) ===")
        plan_errors, plan_warnings = check_plan(args.plan, brand)
        for e in plan_errors:
            print(f"  [FAIL] {e}")
        for w in plan_warnings:
            print(f"  [WARN] {w}")
        if plan_errors or (args.strict and plan_warnings):
            sys.exit(1)
        print("[OK] Controllo QA del piano superato.")
        return
    if not args.reel_json:
        parser.error("serve reel_json oppure --plan")

    with open(args.reel_json, encoding="utf-8") as f:
        reel = json.load(f)

    safe = brand.get("delivery", {}).get("safeZone", {"minY": 220, "maxY": 1440})
    min_y = safe.get("minY", 220)
    max_y = safe.get("maxY", 1440)
    qa_cfg = brand.get("qa", {})
    forbid_em = qa_cfg.get("forbidEmDash", True)
    min_face_pct = qa_cfg.get("minFaceVisibilityPct", 65)
    min_font = qa_cfg.get("minCardFontSizePx", 64)
    max_line_words = qa_cfg.get("maxWordsPerCardLine", 4)
    allowed_urls = {norm_word(u) for u in brand.get("allowedExtraUrls", [])}
    if brand.get("website"):
        allowed_urls.add(norm_word(brand["website"]))

    errors = []
    warnings = []

    # 1. Controllo trattini lunghi (—)
    if forbid_em:
        def walk_strings(obj, path="root"):
            if isinstance(obj, str):
                if "—" in obj:
                    errors.append(f"Trattino lungo '—' vietato in {path}: {obj!r}")
            elif isinstance(obj, list):
                for idx, val in enumerate(obj):
                    walk_strings(val, f"{path}[{idx}]")
            elif isinstance(obj, dict):
                for k, val in obj.items():
                    if k == "note":
                        continue
                    walk_strings(val, f"{path}.{k}")
        walk_strings(reel)

    # 2. Controllo takes (opzionale per video puramente visivi / motion senza parlato)
    no_speech = bool(reel.get("noSpeech", False))
    takes = reel.get("takes", [])
    if not takes and not no_speech:
        warnings.append("Nessun take vocale definito (normale per video visivi/B-roll senza parlato).")
    total_take_dur = 0.0
    prev_b = -1.0
    for i, t in enumerate(takes):
        a, b = float(t.get("a", 0)), float(t.get("b", 0))
        if b <= a:
            errors.append(f"take[{i}] ha durata non valida (a={a}, b={b}).")
        if a < prev_b - 0.01:
            errors.append(f"take[{i}] si sovrappone o precede il take precedente (a={a} < {prev_b}).")
        total_take_dur += max(0.0, b - a)
        prev_b = b

    # 3. Controllo captions safe zone e regole
    caps = reel.get("captions", {})
    cap_y = caps.get("y")
    if cap_y is not None and not (min_y <= cap_y <= max_y):
        errors.append(f"captions.y={cap_y} fuori dalla safe zone [{min_y}, {max_y}].")
    max_group = brand.get("captions", {}).get("maxWordsPerGroup")
    if max_group and caps.get("group") and caps["group"] > max_group:
        warnings.append(f"captions.group={caps['group']} supera il limite brand ({max_group}).")

    # 4. Controllo beats (safe zone, font size, parole per riga, copertura viso)
    beats = reel.get("beats", [])
    fullscreen_dur = 0.0
    reel_dir = os.path.dirname(os.path.abspath(args.reel_json))
    words_path = args.words
    if not words_path and reel.get("words"):
        candidate = os.path.join(reel_dir, reel["words"])
        if os.path.isfile(candidate):
            words_path = candidate
        else:
            fallback = os.path.join(reel_dir, "build", "words.whisper.json")
            if os.path.isfile(fallback):
                words_path = fallback
    transcript_tokens = None if no_speech else collect_transcript_words(words_path)
    if transcript_tokens is not None and len(transcript_tokens) == 0:
        no_speech = True
        transcript_tokens = None

    for i, beat in enumerate(beats):
        at = float(beat.get("at", 0))
        to = float(beat.get("to", at))
        if to <= at:
            errors.append(f"beats[{i}] ha durata non valida (at={at}, to={to}).")
        else:
            if beat.get("bg") or beat.get("type") in ("textfx", "scene"):
                fullscreen_dur += (to - at)

        by = beat.get("y")
        if by is not None and not (min_y <= by <= max_y):
            errors.append(f"beats[{i}].y={by} fuori dalla safe zone [{min_y}, {max_y}].")

        for j, line in enumerate(beat.get("lines", [])):
            text = line.get("text", "")
            size = line.get("size")
            if size is not None and size < min_font:
                warnings.append(f"beats[{i}].lines[{j}] ha font size={size}px (< {min_font}px): {text!r}")
            wlist = extract_words(text)
            if len(wlist) > max_line_words:
                warnings.append(f"beats[{i}].lines[{j}] ha {len(wlist)} parole (consigliato <= {max_line_words}): {text!r}")
            if transcript_tokens is not None:
                unknown = []
                for w in wlist:
                    if w in allowed_urls or w in transcript_tokens:
                        continue
                    parts = [p for p in w.split("'") if p]
                    if parts and all(p in transcript_tokens for p in parts):
                        continue
                    unknown.append(w)
                if unknown:
                    (errors if args.strict_words else warnings).append(
                        f"beats[{i}].lines[{j}] contiene parole non trovate letteralmente nel transcript ({', '.join(unknown)}): {text!r}"
                    )

    # 5. Controllo visibilita' del viso
    if total_take_dur > 0:
        face_pct = max(0.0, (total_take_dur - fullscreen_dur) / total_take_dur * 100.0)
        if face_pct < min_face_pct:
            warnings.append(
                f"Visibilita' stimata del viso {face_pct:.1f}% inferiore al target brand ({min_face_pct}%)."
            )
    else:
        face_pct = 0.0

    # Report finale
    print("=== Movieola AI QA Report ===")
    print(f"Reel          : {args.reel_json}")
    print(f"Brand         : {brand.get('name', 'default')}")
    print(f"Durata takes  : {total_take_dur:.2f}s | Grafiche full-screen: {fullscreen_dur:.2f}s | Viso stimato: {face_pct:.1f}%")
    print(f"Errori        : {len(errors)} | Warning: {len(warnings)}")
    for e in errors:
        print(f"  [FAIL] {e}")
    for w in warnings:
        print(f"  [WARN] {w}")

    if errors or (args.strict and warnings):
        sys.exit(1)
    print("[OK] Controllo QA superato.")


if __name__ == "__main__":
    main()
