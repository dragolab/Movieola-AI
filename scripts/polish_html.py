#!/usr/bin/env python3
"""Movieola AI — Post-build HTML polish (parametrizzato via brand.json).

Eseguito dopo build.mjs di Ghost Editor e prima del lint/render HyperFrames:
1. Rimuove tutti i tag <audio id="sfx-..."> artificiali se audio.stripArtificialSfx = true.
2. Rimuove eventuali riquadri scuri .tc-backed dietro i sottotitoli se captions.stripDarkBox = true.
3. Accorcia la salita da maschera tipografica (default 0.38s) per dare piu' respiro alla lettura.
4. Avvolge il contenuto dei beat a tutto schermo in <div id="bN-fade"> (seek-safe per HyperFrames)
   con dissolvenze morbide in ingresso/uscita (piu' rapide sui beat di avvertimento/alertBg).
5. Anticipa il rientro di #tcaps all'inizio della dissolvenza di uscita della schermata grafica,
   evitando parole saltate tra grafiche e parlato.
"""
import argparse
import json
import re
import sys


DEFAULT_CFG = {
    "colors": {"alertBg": "#7A1E1E"},
    "captions": {"stripDarkBox": True},
    "audio": {"stripArtificialSfx": True},
    "polish": {
        "maskRiseDuration": 0.38,
        "normalFadeIn": 0.28,
        "normalFadeOut": 0.36,
        "alertFadeIn": 0.16,
        "alertFadeOut": 0.28,
        "captionLeadIn": 0.32,
    },
}


def load_brand(brand_path):
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    if not brand_path:
        return cfg
    with open(brand_path, encoding="utf-8") as f:
        user = json.load(f)
    for section in ("colors", "captions", "audio", "polish"):
        if isinstance(user.get(section), dict):
            cfg[section].update(user[section])
    return cfg


def polish(html_path, brand_path=None):
    cfg = load_brand(brand_path)
    with open(html_path, encoding="utf-8") as f:
        html = f.read()

    sfx_removed = 0
    if cfg["audio"].get("stripArtificialSfx", True):
        html, sfx_removed = re.subn(r'\s*<audio id="sfx-\d+"[^>]*></audio>', "", html)

    if cfg["captions"].get("stripDarkBox", True):
        html = html.replace(" tc-backed", "")
        html = re.sub(r"\.tc-backed\s*\.tc-in\s*\{[^}]*\}", "", html)

    rise_dur = float(cfg["polish"].get("maskRiseDuration", 0.38))
    html = html.replace("duration: 0.6, ease: KT.OUT", f"duration: {rise_dur}, ease: KT.OUT")

    alert_bg = str(cfg["colors"].get("alertBg", "#7A1E1E")).upper()
    norm_in = float(cfg["polish"].get("normalFadeIn", 0.28))
    norm_out = float(cfg["polish"].get("normalFadeOut", 0.36))
    alert_in = float(cfg["polish"].get("alertFadeIn", 0.16))
    alert_out = float(cfg["polish"].get("alertFadeOut", 0.28))
    cap_lead = float(cfg["polish"].get("captionLeadIn", 0.32))

    beat_re = re.compile(
        r'(<div id="(b\d+)" class="clip layer" data-start="([^"]+)" data-duration="([^"]+)"[^>]*>)(.*?)(</div>)(?=\s*(?:<div id="b\d+"|<div id="tcaps"|<div id="caps"))',
        re.S,
    )
    fade_lines = []
    wrapped_count = 0

    def wrap_beat(m):
        nonlocal wrapped_count
        open_tag, bid, s_str, d_str, inner, close_tag = m.groups()
        if 'class="kt-bg"' not in inner and 'class="scene"' not in inner:
            return m.group(0)
        wrapped_count += 1
        t0 = float(s_str)
        dur = float(d_str)
        t1 = round(t0 + dur, 3)
        is_alert = bool(alert_bg) and alert_bg in inner.upper()
        in_dur = alert_in if is_alert else norm_in
        out_dur = alert_out if is_alert else norm_out
        fid = f"{bid}-fade"
        if t0 > 0.05:
            fade_lines.append(
                f'  ft("#{fid}", {{ opacity: 0 }}, {{ opacity: 1, duration: {in_dur}, ease: "power2.out" }}, {round(t0, 3)});'
            )
            fade_lines.append(
                f'  tl.to("#{fid}", {{ opacity: 0, duration: {out_dur}, ease: "power2.inOut" }}, {round(max(t0 + in_dur, t1 - out_dur), 3)});'
            )
        else:
            fade_lines.append(
                f'  ft("#{fid}", {{ opacity: 1 }}, {{ opacity: 0, duration: {out_dur}, ease: "power2.inOut" }}, {round(max(0.1, t1 - out_dur), 3)});'
            )
        return f'{open_tag}<div id="{fid}" style="position:absolute;inset:0">{inner}</div>{close_tag}'

    html = beat_re.sub(wrap_beat, html)

    def shift_cap_in(m):
        t = float(m.group(1))
        t_new = round(max(0.0, t - cap_lead), 3)
        return f'tl.to("#tcaps", {{ autoAlpha: 1, duration: 0.22, ease: "power2.out" }}, {t_new});'

    html = re.sub(
        r'tl\.to\("#tcaps",\s*\{\s*autoAlpha:\s*1,\s*duration:\s*0\.12\s*\},\s*([0-9.]+)\);',
        shift_cap_in,
        html,
    )
    html = re.sub(
        r'tl\.to\("#tcaps",\s*\{\s*autoAlpha:\s*0,\s*duration:\s*0\.08\s*\},\s*([0-9.]+)\);',
        r'tl.to("#tcaps", { autoAlpha: 0, duration: 0.18, ease: "power2.in" }, \1);',
        html,
    )

    marker = '  window.__timelines["main"] = tl;'
    assert marker in html, "Marker window.__timelines[\"main\"] non trovato in index.html"
    inject = "  // soft full-screen beat transitions (Movieola polish_html.py)\n" + "\n".join(fade_lines) + "\n" + marker
    html = html.replace(marker, inject, 1)

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"polish_html: removed {sfx_removed} SFX tags, applied soft fades to {wrapped_count} beats -> {html_path}")


def main():
    parser = argparse.ArgumentParser(description="Post-build HTML polish for Movieola AI")
    parser.add_argument("html_path", help="Path to index.html generated by Ghost Editor")
    parser.add_argument("--brand", default=None, help="Path to brand.json")
    args = parser.parse_args()
    polish(args.html_path, args.brand)


if __name__ == "__main__":
    main()
