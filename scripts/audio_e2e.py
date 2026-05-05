"""End-to-end with REAL audio: synthesized child reading 'the cat sat on the mat'."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from engine import progress, tutor

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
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


def synth_speech(text: str, out: Path, voice: str = "Samantha") -> Path:
    aiff = out.with_suffix(".aiff")
    subprocess.run(["say", "-v", voice, "-o", str(aiff), text], check=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(aiff), "-ar", "16000", "-ac", "1", str(out)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    aiff.unlink(missing_ok=True)
    return out


def main() -> None:
    progress.init_db()
    cid = progress.get_or_create_child("Aanya", "en")["child_id"]
    img = render_page("The cat sat on the mat.\nIt was a sunny day.", DATA / "e2e_page.jpg")

    print("--- correct read ---")
    audio = synth_speech("The cat sat on the mat", DATA / "e2e_correct.wav")
    r = tutor.coach(
        child_id=cid, child_language="en", book_id="e2e", line_idx=0,
        expected_line="The cat sat on the mat.",
        page_image_path=img, audio_path=audio,
    )
    print(f"  heard: {r.heard_transcript!r}")
    print(f"  speech: {r.coaching_speech!r}")
    print(f"  miscued: {r.miscued_word}, advance: {r.advance}")

    print("\n--- miscue: 'sunny' → 'funny' ---")
    audio = synth_speech("It was a funny day", DATA / "e2e_miscue.wav")
    r = tutor.coach(
        child_id=cid, child_language="en", book_id="e2e", line_idx=1,
        expected_line="It was a sunny day.",
        page_image_path=img, audio_path=audio,
    )
    print(f"  heard: {r.heard_transcript!r}")
    print(f"  speech: {r.coaching_speech!r}")
    print(f"  miscued: {r.miscued_word}, advance: {r.advance}")

    print("\n--- progress ---")
    print(progress.session_summary(cid, since_minutes=10))


if __name__ == "__main__":
    main()
