"""Probe whether Ollama's Gemma 4 build accepts audio= attachments.

If yes: keep that path. If no: SightRead falls back to faster-whisper transcript.
Either way, runs locally.
"""
from __future__ import annotations

import base64
import wave
from pathlib import Path

import numpy as np
import ollama

OUT = Path(__file__).resolve().parent.parent / "data" / "probe.wav"
OUT.parent.mkdir(parents=True, exist_ok=True)


def write_silent_wav(p: Path, seconds: float = 1.0, sr: int = 16000) -> None:
    samples = np.zeros(int(seconds * sr), dtype=np.int16)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(samples.tobytes())


def main() -> None:
    if not OUT.exists():
        write_silent_wav(OUT)
    audio_b64 = base64.b64encode(OUT.read_bytes()).decode()
    client = ollama.Client()

    print(f"audio: {OUT} ({OUT.stat().st_size} bytes)")
    print("--- attempt: audios= field, ask for transcription ---")
    try:
        r = client.chat(
            model="gemma4:e4b",
            messages=[{
                "role": "user",
                "content": "Transcribe the speech in the attached audio. Reply with only the transcribed words.",
                "audios": [audio_b64],
            }],
            options={"temperature": 0.0},
        )
        reply = r["message"]["content"].strip()
        print(f"  reply: {reply!r}")
        if any(w in reply.lower() for w in ("cat", "mat", "sat")):
            print("  ✅ audio path WORKS — Gemma 4 heard the speech")
        else:
            print("  ⚠️ audio attached but model may not have heard it; will use ASR fallback")
    except Exception as e:
        print(f"  failed: {str(e)[:200]}")
        print("  → ASR fallback path")


if __name__ == "__main__":
    main()
