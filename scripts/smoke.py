"""End-to-end smoke test: render a page, register it, run a turn with a transcript."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from engine import page as page_mod
from engine import progress, tutor

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)


def render_page(text: str, out: Path) -> Path:
    img = Image.new("RGB", (1200, 1600), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia.ttf", 56)
    except OSError:
        font = ImageFont.load_default()
    d.text((120, 200), text, fill="black", font=font)
    img.save(out, "JPEG", quality=92)
    return out


def main() -> None:
    progress.init_db()
    child = progress.get_or_create_child("Aanya", "en")
    cid = child["child_id"]
    print(f"child_id = {cid}")

    page_text = "The cat sat on the mat.\nIt was a sunny day.\nThe cat saw a fish."
    img_path = render_page(page_text, DATA / "smoke_page.jpg")
    print(f"rendered page: {img_path}")

    print("\n--- registering page (Gemma 4 vision) ---")
    pg = page_mod.register_page(img_path)
    print(f"language: {pg.language}, lines: {len(pg.lines)}")
    for ln in pg.lines:
        print(f"  [{ln.idx}] ({ln.level}) {ln.text!r}")

    if not pg.lines:
        print("no lines parsed; aborting")
        return

    print("\n--- turn 1: child reads correctly ---")
    r = tutor.coach(
        child_id=cid,
        child_language="en",
        book_id="smoke",
        line_idx=0,
        expected_line=pg.lines[0].text,
        page_image_path=img_path,
        audio_path=None,
        heard_transcript="The cat sat on the mat.",
    )
    print(f"  speech: {r.coaching_speech!r}")
    print(f"  miscued: {r.miscued_word}, advance: {r.advance}")

    print("\n--- turn 2: child says wrong word ---")
    r = tutor.coach(
        child_id=cid,
        child_language="en",
        book_id="smoke",
        line_idx=1,
        expected_line=pg.lines[1].text if len(pg.lines) > 1 else "It was a sunny day.",
        page_image_path=img_path,
        audio_path=None,
        heard_transcript="It was a funny day.",
    )
    print(f"  speech: {r.coaching_speech!r}")
    print(f"  miscued: {r.miscued_word}, advance: {r.advance}")

    print("\n--- progress summary ---")
    s = progress.session_summary(cid, since_minutes=10)
    print(s)


if __name__ == "__main__":
    main()
