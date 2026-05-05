"""Gemma 4 orchestration: one multimodal turn = (page image + audio + expected text) → coaching."""
from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import ollama

from . import progress, prompts

MODEL = os.environ.get("SIGHTREAD_MODEL", "gemma4:e4b")
# Gemma 4 E2B/E4B supports native audio input per the model card. Ollama's
# current build silently drops audio attachments, so we transcribe locally
# with faster-whisper and pass the transcript. Both run fully on-device;
# the moment Ollama wires audios=, flip SIGHTREAD_AUDIO_INPUT=1 to skip ASR.
USE_AUDIO_INPUT = os.environ.get("SIGHTREAD_AUDIO_INPUT", "0") == "1"


@dataclass
class CoachResponse:
    coaching_speech: str
    miscued_word: str | None
    advance: bool
    heard_transcript: str | None
    raw: dict[str, Any]


def _b64(p: str | Path) -> str:
    return base64.b64encode(Path(p).read_bytes()).decode()


def _build_messages(
    *,
    child_id: int,
    child_language: str,
    book_id: str,
    line_idx: int,
    expected_line: str,
    page_image_path: str | Path,
    heard_transcript: str | None,
    audio_path: str | Path | None,
) -> list[dict[str, Any]]:
    user_text = prompts.TURN_USER_TEMPLATE.format(
        child_id=child_id,
        child_language=child_language,
        book_id=book_id,
        line_idx=line_idx,
        expected_line=expected_line,
        heard_transcript=heard_transcript or "(audio attached, transcribe yourself)",
    )
    msg: dict[str, Any] = {
        "role": "user",
        "content": user_text,
        "images": [_b64(page_image_path)],
    }
    if USE_AUDIO_INPUT and audio_path is not None:
        # Gemma 4 E2B/E4B accepts audio attachments. Ollama expects raw bytes
        # or a file path under the "audios" field on capable builds.
        msg["audios"] = [_b64(audio_path)]
    return [
        {"role": "system", "content": prompts.SYSTEM},
        msg,
    ]


_WHISPER = None


def _whisper():
    global _WHISPER
    if _WHISPER is not None:
        return _WHISPER
    from faster_whisper import WhisperModel  # type: ignore
    # tiny is ~75MB, multilingual, runs realtime on CPU. Cached once.
    size = os.environ.get("SIGHTREAD_ASR_SIZE", "tiny")
    _WHISPER = WhisperModel(size, compute_type="int8")
    return _WHISPER


def _transcribe_fallback(audio_path: str | Path, language: str | None = None) -> str:
    try:
        m = _whisper()
    except ImportError:
        return ""
    kwargs = {"vad_filter": True}
    if language and language != "en":
        kwargs["language"] = language
    segments, _ = m.transcribe(str(audio_path), **kwargs)
    return " ".join(s.text.strip() for s in segments).strip()


def coach(
    *,
    child_id: int,
    child_language: str,
    book_id: str,
    line_idx: int,
    expected_line: str,
    page_image_path: str | Path,
    audio_path: str | Path | None,
    heard_transcript: str | None = None,
) -> CoachResponse:
    """Run one read-along turn end-to-end. Returns coaching response and side-effects via tools."""
    if heard_transcript is None and audio_path is not None and not USE_AUDIO_INPUT:
        heard_transcript = _transcribe_fallback(audio_path, child_language)

    messages = _build_messages(
        child_id=child_id,
        child_language=child_language,
        book_id=book_id,
        line_idx=line_idx,
        expected_line=expected_line,
        page_image_path=page_image_path,
        heard_transcript=heard_transcript,
        audio_path=audio_path,
    )

    client = ollama.Client()
    raw: dict[str, Any] = {}

    # Up to 3 tool-calling rounds — model logs the attempt, optionally fetches drill words, then returns final JSON.
    for _ in range(3):
        try:
            resp = client.chat(
                model=MODEL,
                messages=messages,
                tools=progress.TOOL_SCHEMA,
                format="json",
                options={"temperature": 0.3},
            )
        except Exception as e:
            # If audios= isn't accepted by this Ollama build, retry once with ASR transcript.
            if USE_AUDIO_INPUT and audio_path is not None and "audios" in str(e).lower():
                heard_transcript = heard_transcript or _transcribe_fallback(audio_path)
                messages = _build_messages(
                    child_id=child_id,
                    child_language=child_language,
                    book_id=book_id,
                    line_idx=line_idx,
                    expected_line=expected_line,
                    page_image_path=page_image_path,
                    heard_transcript=heard_transcript,
                    audio_path=None,
                )
                continue
            raise

        msg = resp["message"]
        raw = dict(resp)
        tool_calls = msg.get("tool_calls") or []
        if tool_calls:
            messages.append(msg)
            for tc in tool_calls:
                fname = tc["function"]["name"]
                fargs = tc["function"].get("arguments", {})
                result = progress.dispatch(fname, fargs)
                messages.append(
                    {"role": "tool", "name": fname, "content": json.dumps(result)}
                )
            continue

        content = (msg.get("content") or "").strip()
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            parsed = {"coaching_speech": content[:200], "miscued_word": None, "advance": False}
        return CoachResponse(
            coaching_speech=parsed.get("coaching_speech", ""),
            miscued_word=parsed.get("miscued_word"),
            advance=bool(parsed.get("advance", False)),
            heard_transcript=heard_transcript,
            raw=raw,
        )

    return CoachResponse(
        coaching_speech="(let's try that line again)",
        miscued_word=None,
        advance=False,
        heard_transcript=heard_transcript,
        raw=raw,
    )
