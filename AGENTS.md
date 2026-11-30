# OpenMontage

**MANDATORY: Read `AGENT_GUIDE.md` before responding to ANY user message.**

Do not act on the user's request until you have read AGENT_GUIDE.md.
It contains routing rules that determine your first action based on what the user asked.
Skipping it WILL cause you to take the wrong action.

There are no instructions in this file. All instructions are in AGENT_GUIDE.md.

## User preference: Music generation (local)

Music must be usable commercially. For any music / song generation, use:

1. **ACE-Step 1.5** — primary (MIT; generated music cleared for commercial use). Local API server on `:8001`; invoke via `local-webui/engines.py:run_acestep` (supports `bpm`, `key_scale`, `time_signature`, `vocal_language`, duration, cover/extract). `run_music(style, lyrics)` also routes here by default.
2. **YuE2** — do **NOT** use for deliverables: its weights are CC BY-NC 4.0 (non-commercial; companies need a separate license from M-A-P). Only for explicitly non-commercial tests, opted in with `ALLOW_NONCOMMERCIAL_MODELS=1`.

Do **NOT** use `minimax_music_local` / MiniMax Music 3: its weights have been deleted and the tool is disabled by user request. Also do not silently fall back to cloud music APIs (Suno/ElevenLabs/etc.) without asking first; Suno output is commercial only on the user's own Pro+ plan and may not be turned into sample libraries or AI training data (Suno terms #10). `freesound_music` filters out non-commercial licenses by default (`commercial_only: true`).
