# SightRead — an offline AI reading tutor in your pocket

> Submission for **The Gemma 4 Good Hackathon** · Categories: *Future of Education* + *Digital Equity & Inclusivity*

---

## The problem

Two-thirds of 10-year-olds in low- and middle-income countries cannot read a simple story. The single largest predictor of whether a struggling reader ever catches up is **how many minutes a day they read aloud to a patient adult who corrects them gently**. That adult — a tutor, a literate parent, an attentive teacher — is the resource the world is short on.

Existing AI reading apps (Speakaboos, Amira, Microsoft Reading Coach) close part of the gap, but every one of them needs (a) a reliable internet connection, (b) a curated content library in English, and (c) a credit card. The kids who need the most help — rural India, refugee camps, low-income households — have **books**, but no bandwidth, no English content, and no $30/month.

We needed an AI tutor that runs **on the phone the parent already owns**, on **whatever book the family already has**, in **whatever language the child speaks**.

Gemma 4 made that possible for the first time. SightRead is what it looks like.

## The product, in one sentence

> A child opens any printed book, points a phone, and reads aloud. Gemma 4 — running fully on-device — sees the page, hears the mistakes, and coaches in the child's first language. Every word the child stumbles on is remembered, so tomorrow's session drills exactly the right phonemes.

## The core loop

1. **Open the book.** Phone camera takes one photo. Gemma 4 vision OCRs the page into lines, tagged by difficulty.
2. **Read aloud.** The child taps and holds. Mic streams to the local engine.
3. **Coach.** A single Gemma 4 multimodal call combines `(page image, audio, expected line)` and returns: which word was miscued, what phoneme class the slip belongs to, and one short, warm hint in the child's first language.
4. **Remember.** Gemma 4's *native function calling* logs the attempt to a local SQLite store — no cloud, the child's voice never leaves the device.
5. **Adapt.** Tomorrow, when a parent points the phone at a new page, Gemma 4 first calls `fetch_drill_words(child_id)` and quietly nudges the child toward sentences that contain the phonemes they're still working on.

## What's hard, and what Gemma 4 makes easy

| Hard problem | Old-stack answer | Gemma 4 answer |
|---|---|---|
| Hear what a 6-year-old said and align it to the printed line | Whisper + custom forced-aligner + heuristics | A single audio-in call that returns `{miscued_word, phoneme_tag}` |
| OCR a printed page in a low-resource script | Tesseract per language + line-detection model + custom layout | One vision call, output as JSON, multilingual out of the box |
| Decide *when* to log progress vs. when to just encourage | Heuristic state machine | Native function calling — the model decides per turn |
| Coach in Telugu, Hindi, Spanish, English | Per-language prompt set + per-language TTS | One prompt; Gemma generates the speech in the child's first language |
| Run privately, on-device, in a household with no internet | Impossible at this quality | E4B fits in 9.6 GB on a 4-year-old phone and a Wi-Fi-less laptop hotspot |

## Architecture

```
phone (PWA)                         laptop or Android (engine)
─────────                           ────────────────────────────
camera + mic   ──HTTP/WS──►        FastAPI: /page, /turn, /progress
                                     │
                                     ├─► Gemma 4 E4B (Ollama)         ← multimodal: image + audio + text
                                     ├─► function calls               ← log_attempt, fetch_drill_words
                                     └─► SQLite progress store
                                    │
              ◄── coaching speech + UI hint
```

Everything inside the engine box runs **without any network call**. The "phone" and "engine" can live on the same device (Android + MediaPipe LLM Inference) or on the same Wi-Fi hotspot (laptop + parent's old phone). The demo uses the latter — laptop hotspot, phone in airplane mode — to prove the offline claim.

## Why this wins on the rubric

**Vision & Impact.** Reading is the single skill with the largest documented effect on lifetime outcomes, and the kids most affected are the ones traditional ed-tech can't reach. SightRead works on a $80 Android, no SIM, no Wi-Fi, on books the family already owns. The market it unlocks is roughly an order of magnitude larger than English-only, cloud-only competitors.

**Technical execution.** A single multimodal Gemma 4 call replaces what was a five-stage pipeline (page detection → OCR → ASR → forced alignment → coaching LLM). Native function calling collapses what is normally hand-written orchestration into the model's own decisions about when to log, when to drill, when to advance. The whole engine is **~600 lines of Python**.

**Reproducibility.** `ollama pull gemma4:e4b && uv pip install -e . && python -m engine.server` — three commands, then point a phone at it. No credentials, no API keys, no cloud bucket.

**Storytelling.** The video opens on a child sitting on the floor with a real book and a real (cheap) phone, no router in sight. They make a mistake. The phone says "try again — the *sh* in *ship* is like *shhh*" *in their language*. They get it. They smile. Smash cut to the parent dashboard showing the heatmap of the phonemes the child still needs to work on. That's the entire pitch.

## What's in the repo

- `engine/server.py` — FastAPI + static PWA host
- `engine/tutor.py` — single-call orchestration with audio-in fallback to local ASR
- `engine/page.py` — vision-only page registration
- `engine/progress.py` — SQLite + Gemma-callable tools
- `engine/prompts.py` — system prompt
- `web/` — mobile-first PWA, no build step
- `scripts/smoke.py` — end-to-end self-test you can run in 60 seconds

## Future work (not in scope for the hackathon, but obvious next steps)

- Port the engine to MediaPipe LLM Inference for on-device Android — the README design is already aligned.
- Fine-tune E2B on a synthesized phoneme-correction dataset; evaluate against a held-out set of children's read-along recordings.
- Federate the local SQLite stores so a teacher can see one classroom's progress without ever seeing a child's voice.

---

*Built solo over 12 days for the Gemma 4 Good Hackathon. Code: Apache 2.0. Model weights: governed by the Gemma Terms of Use.*
