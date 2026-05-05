"""SightRead local API + static PWA host. Runs on the parent's laptop or an Android with Termux."""
from __future__ import annotations

import asyncio
import os
import time
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import page as page_mod
from . import progress, tutor

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
WEB = ROOT / "web"
DATA.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="SightRead")
progress.init_db()

# In-memory page cache: book_id -> Page
PAGES: dict[str, page_mod.Page] = {}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "model": tutor.MODEL, "ts": time.time()}


@app.post("/child")
def child(name: str = Form(...), language: str = Form("en")) -> dict[str, Any]:
    return progress.get_or_create_child(name=name, language=language)


@app.post("/page")
async def page(image: UploadFile = File(...)) -> dict[str, Any]:
    """Upload a phone photo of a book page → registered Page."""
    book_id = uuid.uuid4().hex[:10]
    img_path = DATA / f"page_{book_id}.jpg"
    img_path.write_bytes(await image.read())
    pg = await asyncio.to_thread(page_mod.register_page, img_path)
    PAGES[book_id] = pg
    return {"book_id": book_id, "page": pg.to_json(), "image_path": str(img_path)}


@app.post("/turn")
async def turn(
    child_id: int = Form(...),
    child_language: str = Form("en"),
    book_id: str = Form(...),
    line_idx: int = Form(...),
    audio: UploadFile | None = File(None),
    heard_transcript: str | None = Form(None),
) -> dict[str, Any]:
    pg = PAGES.get(book_id)
    if pg is None:
        return JSONResponse({"error": "unknown book_id; call /page first"}, status_code=404)
    if line_idx >= len(pg.lines):
        return {"done": True, "coaching_speech": "Great job — you finished the page!"}

    audio_path: Path | None = None
    if audio is not None:
        audio_path = DATA / f"audio_{book_id}_{line_idx}_{uuid.uuid4().hex[:6]}.wav"
        audio_path.write_bytes(await audio.read())

    img_path = DATA / f"page_{book_id}.jpg"
    expected = pg.lines[line_idx].text

    resp = await asyncio.to_thread(
        tutor.coach,
        child_id=child_id,
        child_language=child_language,
        book_id=book_id,
        line_idx=line_idx,
        expected_line=expected,
        page_image_path=img_path,
        audio_path=audio_path,
        heard_transcript=heard_transcript,
    )
    return {
        "coaching_speech": resp.coaching_speech,
        "miscued_word": resp.miscued_word,
        "advance": resp.advance,
        "heard_transcript": resp.heard_transcript,
        "expected": expected,
        "next_line_idx": line_idx + 1 if resp.advance else line_idx,
        "done": (line_idx + 1 >= len(pg.lines)) and resp.advance,
    }


@app.get("/progress/{child_id}")
def child_progress(child_id: int, since_minutes: int = 60) -> dict[str, Any]:
    return progress.session_summary(child_id=child_id, since_minutes=since_minutes)


# Static PWA — keep last so /api routes win
if WEB.exists():
    app.mount("/app", StaticFiles(directory=WEB, html=True), name="app")


def main() -> None:
    import uvicorn

    host = os.environ.get("SIGHTREAD_HOST", "0.0.0.0")
    port = int(os.environ.get("SIGHTREAD_PORT", "8077"))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
