# Audio Director — Serial Drama Pipeline

## When to Use
Tenth stage. Voices, dialogue audio and the sound bed for every episode. Read `skills/meta/korean-clone-workflow.md` and `skills/meta/voice-performance-director.md`, and the Layer 3 skill of every voice tool you use.

## Voice bank (`voice_bank`)
One record per speaking character: engine (a tool from the registry), language, an **approved anchor sample with its transcript**, emotion presets and a status. The same anchor serves every episode; do not regenerate it mid-run.

## Rules
1. **Consent.** A cloned voice must be the user's own voice (`user_supplied_own_voice`) or a licensed library voice. Never clone a third party's voice, and never a public figure, without their consent. Record the anchor `source`.
2. **No silent engine substitution.** If the approved engine is blocked, stop and escalate. A change of engine is a new `decision_log` entry (same category and subject).
3. **Generate per line or short sentence**, then verify with an **independent transcription**: the transcript must match the script. Use `tts_hallucination_guard` where available; cloned voices have been seen reading reference text instead of the script.
4. **Dialogue scenes.** Voice each speaker from their own anchor. Multi-speaker single-pass synthesis is not available as a tool in this version; do not claim it.
5. **Lip-sync** is a deliberate pass (`lip_sync`), decided per shot, not a default.
6. **Sound bed.** A dedicated ambience/SFX generator is not available in this version; use `music_gen`, library audio or none, and say which. Mix with `audio_mixer` and normalize with `audio_enhance`.
7. Generate native audio inside a video model only when the pilot proved it usable; otherwise generate silent video and add audio here.

## Output
Schema-valid `voice_bank`. Gated: checkpoint `awaiting_human` (voice samples need a listening approval) and **end your turn**.
