#!/usr/bin/env python3
"""Movieola AI — Genera un contact sheet 6x2 dai frame di approval.html."""
import base64
import io
import re
import sys
from PIL import Image, ImageDraw


def main():
    if len(sys.argv) < 3:
        print("Uso: contact.py <approval.html> <out.jpg> [start_index]")
        sys.exit(1)

    with open(sys.argv[1], encoding="utf-8") as f:
        html = f.read()

    imgs = re.findall(r"data:image/(?:jpeg|png|webp);base64,([A-Za-z0-9+/=]+)", html)
    frames = []
    for b in imgs:
        im = Image.open(io.BytesIO(base64.b64decode(b))).convert("RGB")
        if im.height > im.width and im.width >= 200:
            frames.append(im)

    if not frames:
        print("contact.py: nessun frame portrait trovato in", sys.argv[1])
        return

    w, h = 270, 480
    cols = 6
    start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    sel = frames[start : start + 12]
    if not sel:
        return

    rows = (len(sel) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), "black")
    draw = ImageDraw.Draw(sheet)
    for i, frame in enumerate(sel):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(frame.resize((w, h)), (x, y))
        draw.text((x + 6, y + 6), str(start + i), fill="yellow")
    sheet.save(sys.argv[2])
    print(f"contact.py: salvati {len(sel)} frame -> {sys.argv[2]}")


if __name__ == "__main__":
    main()
