"""Page registration: take a phone photo of a printed page → expected lines + word boxes.

Uses Gemma 4 vision for OCR + layout. The output is the source of truth the read-along loop uses.
"""
from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import ollama

MODEL = os.environ.get("SIGHTREAD_MODEL", "gemma4:e4b")

PAGE_SYSTEM = """You are a page reader. Look at the photo of a printed book page and return its readable content as JSON.

Return:
{
  "lines": [
    {"idx": 0, "text": "The cat sat on the mat.", "level": "easy|medium|hard"}
  ],
  "language": "en",
  "title_guess": "..."
}

Rules:
- Only include the body text the child should read aloud. Skip page numbers, headers, captions.
- Preserve original line breaks. One line per visible line on the page.
- Difficulty is your judgement of word complexity for a 5–9-year-old."""


@dataclass
class Line:
    idx: int
    text: str
    level: str = "easy"


@dataclass
class Page:
    lines: list[Line]
    language: str
    title_guess: str | None = None

    def to_json(self) -> dict[str, Any]:
        return {
            "lines": [asdict(l) for l in self.lines],
            "language": self.language,
            "title_guess": self.title_guess,
        }


def register_page(image_path: str | Path) -> Page:
    img_b64 = base64.b64encode(Path(image_path).read_bytes()).decode()
    client = ollama.Client()
    resp = client.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": PAGE_SYSTEM},
            {"role": "user", "content": "Read this page.", "images": [img_b64]},
        ],
        format="json",
        options={"temperature": 0.1},
    )
    content = resp["message"]["content"]
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        data = {"lines": [], "language": "en"}
    lines = [
        Line(idx=l.get("idx", i), text=l["text"], level=l.get("level", "easy"))
        for i, l in enumerate(data.get("lines", []))
        if l.get("text", "").strip()
    ]
    return Page(
        lines=lines,
        language=data.get("language", "en"),
        title_guess=data.get("title_guess"),
    )
