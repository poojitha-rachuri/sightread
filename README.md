# SightRead

**Offline AI reading tutor that runs on a phone.**

Point a phone at any printed book. The child reads aloud. SightRead — running Gemma 4 fully on-device — sees the page, hears the mistakes, and coaches in the child's own language. No cloud. No subscription. No internet required.

> Built for the Gemma 4 Good Hackathon (Education + Digital Equity).

## Why

200 million children worldwide can't read at grade level. Existing reading apps need cloud GPUs, English content, and a credit card. The kids who need help most have books, but no bandwidth and no $30/month.

Gemma 4 changes the math: a 4B-parameter multimodal model that fits on a 4-year-old Android phone, sees pages, hears speech, and calls tools — without leaving the device.

## How it works

1. **Open the book.** Phone camera registers the page → expected text + word boxes.
2. **Read aloud.** Mic streams to the on-device engine.
3. **Coach.** Gemma 4 compares heard vs. expected, identifies the miscued word and the phoneme class, and gives a gentle hint in the child's language.
4. **Remember.** Native function calling logs the attempt to a local SQLite store, so next session SightRead picks passages that drill the child's specific weaknesses.

## Run it

```bash
# 1. Pull the model (one time)
ollama pull gemma4:e4b

# 2. Install + start the engine
uv venv && source .venv/bin/activate
uv pip install -e .
python -m engine.server  # → http://localhost:8077

# 3. Open the PWA on your phone (same Wi-Fi)
# http://<laptop-ip>:8077/app
```

## Architecture

```
phone (PWA)            laptop (your existing Mac, or any Android with MediaPipe)
─────────              ────────────────────────────
camera + mic   ───►    FastAPI /turn
                        │
                        ├─► Gemma 4 E4B (Ollama)   ← multimodal: page image + audio + expected text
                        ├─► function calls         ← log_attempt, fetch_drill_words
                        └─► SQLite progress store
                       │
              ◄────  coaching speech + UI hint
```

Everything in the dashed box runs on one machine, with zero network calls during a session.

## License

Code: Apache 2.0. Model weights: governed by the [Gemma Terms of Use](https://ai.google.dev/gemma/terms).
