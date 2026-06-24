"""Generate assets/icon.ico (the app/installer icon) with Pillow.

Run in CI before PyInstaller so we don't commit a binary. Draws a slate-blue
microphone on a rounded square, matching the dashboard brand mark.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ACCENT = (79, 107, 237, 255)
BG = (20, 22, 28, 255)


def render(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64.0
    # rounded background
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=int(14 * s), fill=BG)
    # mic capsule
    d.rounded_rectangle([25 * s, 12 * s, 39 * s, 38 * s], radius=int(7 * s), fill=ACCENT)
    # cradle arc
    d.arc([18 * s, 20 * s, 46 * s, 44 * s], start=20, end=160, fill=ACCENT, width=max(2, int(4 * s)))
    # stem + base
    d.line([32 * s, 44 * s, 32 * s, 52 * s], fill=ACCENT, width=max(2, int(4 * s)))
    d.line([24 * s, 52 * s, 40 * s, 52 * s], fill=ACCENT, width=max(2, int(4 * s)))
    return img


def main() -> None:
    out = Path(__file__).resolve().parent / "icon.ico"
    sizes = [16, 24, 32, 48, 64, 128, 256]
    base = render(256)
    base.save(out, sizes=[(x, x) for x in sizes])
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
