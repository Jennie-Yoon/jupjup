#!/usr/bin/env python3
"""PWA 아이콘 생성. pip install pillow 후 한 번만 돌리면 된다."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"
OUT = Path(__file__).resolve().parent.parent / "icons"


def icon(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = int(size * 0.22)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=(17, 20, 24, 255))
    try:
        font = ImageFont.truetype(FONT, int(size * 0.52))
    except OSError:
        font = ImageFont.load_default()
    text = "줍"
    box = d.textbbox((0, 0), text, font=font)
    d.text(
        ((size - (box[2] - box[0])) / 2 - box[0], (size - (box[3] - box[1])) / 2 - box[1] - size * 0.02),
        text,
        font=font,
        fill=(255, 255, 255, 255),
    )
    return img


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for s in (192, 512):
        icon(s).save(OUT / f"icon-{s}.png")
    print("icons written to", OUT)
