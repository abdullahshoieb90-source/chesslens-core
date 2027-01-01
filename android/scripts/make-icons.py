#!/usr/bin/env python3
"""Render the launcher icons (the ChessLens brand glyph) into mipmap-*dpi.

The vector equivalent lives in res/drawable/ic_launcher_foreground.xml and is
used by the adaptive icon on API 26+. These PNGs cover API 24–25 launchers.

    python android/scripts/make-icons.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

RES = Path(__file__).resolve().parent.parent / "app/src/main/res"

BACKGROUND = (15, 17, 22, 255)      # #0F1116
INK = (242, 239, 232, 255)          # #F2EFE8
ACCENT = (212, 161, 74, 255)        # #D4A14A
SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def render(size: int) -> Image.Image:
    """Full-bleed square icon at `size` px."""
    scale = 4  # supersample, then downscale for clean edges
    s = size * scale
    img = Image.new("RGBA", (s, s), BACKGROUND)
    d = ImageDraw.Draw(img)

    # Glyph geometry mirrors the app header mark: four quadrant squares (two
    # filled, two outlined) around a gold centre dot.
    margin = s * 0.20
    span = s - 2 * margin
    gap = span * 0.11
    cell = (span - gap) / 2
    stroke = max(1, int(s * 0.022))
    coords = [
        (margin, margin, True),                      # top-left, filled
        (margin + cell + gap, margin, False),        # top-right, outlined
        (margin, margin + cell + gap, False),        # bottom-left, outlined
        (margin + cell + gap, margin + cell + gap, True),  # bottom-right, filled
    ]
    for x, y, filled in coords:
        box = (x, y, x + cell, y + cell)
        if filled:
            d.rectangle(box, fill=INK)
        else:
            d.rectangle(box, outline=INK, width=stroke)

    centre = s / 2
    dot = s * 0.055
    d.ellipse((centre - dot, centre - dot, centre + dot, centre + dot), fill=ACCENT)

    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    for density, size in SIZES.items():
        out = RES / f"mipmap-{density}"
        out.mkdir(parents=True, exist_ok=True)
        path = out / "ic_launcher.png"
        render(size).save(path, "PNG")
        print(f"wrote {path.relative_to(RES.parent.parent.parent)} ({size}px)")


if __name__ == "__main__":
    main()
