"""Generate the Kaggle submission cover image. Pure PIL, no external services."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "cover.png"

W, H = 1600, 840
BG = (26, 29, 36)
INK = (245, 244, 238)
MUTED = (163, 167, 179)
ACCENT = (255, 181, 71)
GLOW = (255, 181, 71, 60)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        "/System/Library/Fonts/SFNS.ttf",
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/System/Library/Fonts/Supplemental/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Georgia.ttf",
    )
    for c in candidates:
        try:
            return ImageFont.truetype(c, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main() -> None:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # Soft accent glow in upper-right
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    gd.ellipse((W - 700, -300, W + 200, 600), fill=GLOW)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(120))
    img = Image.alpha_composite(img.convert("RGBA"), glow_layer).convert("RGB")
    d = ImageDraw.Draw(img)

    pad = 96

    # Eyebrow
    d.text((pad, pad), "GEMMA 4 GOOD HACKATHON", font=font(22, True), fill=ACCENT)
    d.text((pad, pad + 32), "Education · Digital Equity & Inclusivity", font=font(22), fill=MUTED)

    # Wordmark
    d.text((pad, pad + 110), "SightRead", font=font(180, True), fill=INK)

    # Tagline
    d.text(
        (pad, pad + 320),
        "An offline AI reading buddy.",
        font=font(56),
        fill=INK,
    )
    d.text(
        (pad, pad + 392),
        "Any book. Any language. No internet.",
        font=font(56),
        fill=ACCENT,
    )

    # Repo URL
    d.text(
        (pad, H - pad - 90),
        "github.com/poojitha-rachuri/sightread",
        font=font(24),
        fill=MUTED,
    )

    # Bottom strip: capability chips (proper pills)
    chips = ["Gemma 4 E4B · on-device", "Vision + Audio + Function calling", "PWA + FastAPI"]
    cx = pad
    chip_h = 48
    cy = H - pad - chip_h
    for c in chips:
        f = font(22)
        tw = d.textlength(c, font=f)
        chip_w = int(tw) + 40
        d.rounded_rectangle(
            (cx, cy, cx + chip_w, cy + chip_h),
            radius=chip_h // 2,
            outline=(60, 65, 78),
            width=2,
        )
        d.text((cx + 20, cy + 11), c, font=f, fill=MUTED)
        cx += chip_w + 14

    img.save(OUT, "PNG")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
