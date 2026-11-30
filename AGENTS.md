# OpenMontage

**MANDATORY: Read `AGENT_GUIDE.md` before responding to ANY user message.**

Do not act on the user's request until you have read AGENT_GUIDE.md.
It contains routing rules that determine your first action based on what the user asked.
Skipping it WILL cause you to take the wrong action.

There are no instructions in this file. All instructions are in AGENT_GUIDE.md.

## User preference: Music generation (local)

For any music / song generation, use these local engines only, in this order:

1. **YuE2** — primary. Local MLX at `~/YuE2-3B-MLX/8bit`; invoke via `local-webui/engines.py:run_music` (style + lyrics, optional `--cot`, seed, steps).
2. **ACE-Step 1.5** — also approved. Local API server on `:8001`; invoke via `local-webui/engines.py:run_acestep` (supports `bpm`, `key_scale`, `time_signature`, `vocal_language`, duration, cover/extract).

Do **NOT** use `minimax_music_local` / MiniMax Music 3: its weights have been deleted and the tool is disabled by user request. Also do not silently fall back to cloud music APIs (Suno/ElevenLabs/etc.) without asking first.
