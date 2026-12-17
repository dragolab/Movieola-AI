#!/usr/bin/env python3
"""Sottotitoli "bruciati" nel video esportato dalla timeline di Movieola Studio.

Legge un JSON {"words": [{"text","start","end"}], "style": {...}} con parole gia' collocate sul tempo
del video finale, crea un file .ass (libass) secondo lo stile scelto e lo imprime nel video con FFmpeg.

Uso:
    captions_burn.py --video in.mp4 --captions captions.timeline.json --out out.mp4 [--crf 18]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
# Font TTF inclusi nel core: libass non legge i .woff2, quindi passiamo una cartella con i .ttf
FONT_DIRS = [
    ROOT / "skills" / "core" / "shorts" / "remotion" / "public" / "fonts",
    ROOT / "assets" / "fonts",
]

DEFAULT_STYLE: dict[str, Any] = {
    "font": "Montserrat",
    "sizePct": 4.2,
    "bold": True,
    "uppercase": False,
    "textColor": "#FFFFFF",
    "highlightColor": "#FFFFFF",
    "outlineColor": "#000000",
    "outlineWidth": 3,
    "boxColor": "#000000",
    "boxOpacity": 0.0,
    "position": "bottom",
    "marginPct": 22,
    "wordsPerGroup": 4,
    "animation": "none",
}


def ass_color(hex_color: str, alpha: float = 0.0) -> str:
    """#RRGGBB -> &HAABBGGRR (alpha 0 = opaco, 1 = trasparente)."""
    h = (hex_color or "#FFFFFF").lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        h = "FFFFFF"
    a = max(0, min(255, int(round(alpha * 255))))
    return f"&H{a:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    cs = int(round(sec * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def group_words(words: list[dict[str, Any]], per_group: int, max_gap: float = 0.7) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    for w in words:
        prev = cur[-1] if cur else None
        gap_break = prev is not None and float(w["start"]) - float(prev["end"]) > max_gap
        punct_break = prev is not None and re.search(r"[.!?…]$", str(prev["text"])) is not None
        if len(cur) >= per_group or gap_break or punct_break:
            if cur:
                groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def build_ass(words: list[dict[str, Any]], style: dict[str, Any], width: int, height: int) -> str:
    st = {**DEFAULT_STYLE, **(style or {})}
    size = max(12, int(round(float(st["sizePct"]) / 100.0 * height)))
    box = float(st.get("boxOpacity") or 0) > 0.01
    scale = height / 1080.0
    outline_w = max(0.0, float(st.get("outlineWidth") or 0)) * scale
    align = {"bottom": 2, "middle": 5, "top": 8}.get(str(st.get("position")), 2)
    margin_v = int(round(float(st.get("marginPct") or 0) / 100.0 * height)) if align != 5 else 0
    margin_h = int(round(width * 0.06))
    primary = ass_color(st["textColor"])
    if box:
        # BorderStyle 3 = riquadro: libass usa OutlineColour per il riquadro, Outline come margine interno
        border_style = 3
        outline_col = ass_color(st["boxColor"], 1.0 - float(st["boxOpacity"]))
        back_col = outline_col
        outline_w = max(4.0, size * 0.22)
    else:
        border_style = 1
        outline_col = ass_color(st["outlineColor"])
        back_col = ass_color("#000000", 1.0)
    bold = -1 if st.get("bold") else 0
    font = re.sub(r"[^\w \-]", "", str(st.get("font") or "Montserrat")) or "Montserrat"

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Movieola,{font},{size},{primary},{primary},{outline_col},{back_col},{bold},0,0,0,100,100,0,0,"
        f"{border_style},{outline_w:.1f},0,{align},{margin_h},{margin_h},{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    upper = bool(st.get("uppercase"))
    anim = str(st.get("animation") or "none")
    hi = ass_color(st["highlightColor"])
    groups = group_words(words, int(st.get("wordsPerGroup") or 4))
    for gi, group in enumerate(groups):
        texts = [esc(str(w["text"]).upper() if upper else str(w["text"])) for w in group]
        g_start = float(group[0]["start"])
        next_start = float(groups[gi + 1][0]["start"]) if gi + 1 < len(groups) else None
        g_end = float(group[-1]["end"]) + 0.15
        if next_start is not None:
            g_end = min(g_end, next_start)
        g_end = max(g_end, g_start + 0.2)

        if anim == "none":
            lines.append(f"Dialogue: 0,{ass_time(g_start)},{ass_time(g_end)},Movieola,,0,0,0,,{' '.join(texts)}")
            continue
        # Una riga per ogni parola: la parola pronunciata cambia colore (e si ingrandisce con "pop")
        for wi, w in enumerate(group):
            w_start = float(w["start"]) if wi > 0 else g_start
            w_end = float(group[wi + 1]["start"]) if wi + 1 < len(group) else g_end
            if w_end <= w_start:
                continue
            parts = []
            for ti, t in enumerate(texts):
                if ti == wi:
                    tag = f"{{\\c{hi}}}"
                    if anim == "pop":
                        tag = f"{{\\c{hi}\\fscx112\\fscy112}}"
                    parts.append(f"{tag}{t}{{\\r}}")
                else:
                    parts.append(t)
            lines.append(f"Dialogue: 0,{ass_time(w_start)},{ass_time(w_end)},Movieola,,0,0,0,,{' '.join(parts)}")
    return "\n".join(lines) + "\n"


def probe_size(video: str) -> tuple[int, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", video],
        capture_output=True, text=True, check=False,
    )
    try:
        s = json.loads(out.stdout)["streams"][0]
        return int(s["width"]), int(s["height"])
    except Exception:
        return 1080, 1920


def burn(video: str, captions_json: str, out: str, crf: int = 18) -> int:
    data = json.loads(Path(captions_json).read_text(encoding="utf-8"))
    words = [w for w in (data.get("words") or []) if str(w.get("text", "")).strip()]
    if not words:
        print("[INFO] Nessuna parola da sottotitolare: video lasciato invariato.", flush=True)
        if os.path.abspath(video) != os.path.abspath(out):
            shutil.copyfile(video, out)
        return 0
    width, height = probe_size(video)
    with tempfile.TemporaryDirectory(prefix="movieola-cap-") as tmp:
        Path(tmp, "captions.ass").write_text(build_ass(words, data.get("style") or {}, width, height), encoding="utf-8")
        fonts = Path(tmp, "fonts")
        fonts.mkdir()
        for d in FONT_DIRS:
            if d.is_dir():
                for f in d.iterdir():
                    if f.suffix.lower() in (".ttf", ".otf"):
                        shutil.copyfile(f, fonts / f.name)
        tmp_out = str(Path(tmp, "out.mp4"))
        # cwd = cartella temporanea e percorsi relativi: evita i problemi di escape del filtro su Windows
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-i", os.path.abspath(video),
            "-vf", "ass=captions.ass:fontsdir=fonts",
            "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart", tmp_out,
        ]
        res = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            print(f"[WARN] Sottotitoli non applicati: {res.stderr.strip()[-300:]}", flush=True)
            return 1
        shutil.move(tmp_out, out)
    print(f"[OK] Sottotitoli applicati ({len(words)} parole).", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Sottotitoli con stile sul video esportato (libass)")
    ap.add_argument("--video", required=True)
    ap.add_argument("--captions", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--crf", type=int, default=18)
    args = ap.parse_args()
    return burn(args.video, args.captions, args.out, args.crf)


if __name__ == "__main__":
    sys.exit(main())
