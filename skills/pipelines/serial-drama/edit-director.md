# Edit Director — Serial Drama Pipeline

## When to Use
Eleventh stage. Assemble each episode's cut from the selected takes, audio and beat map.

## Rules
- **Follow the beat map.** Cut order, holds and runtime follow `beat_map`; each episode stays inside its runtime budget.
- **Rhythm.** Compare average shot length and close-shot share with the accepted rhythm profile and record the numbers; adjust cuts, not the profile.
- **Opening.** Each episode opens with the planned recap or hook, never a long logo or title.
- **Audio.** Dialogue first, then sound bed; keep the mix consistent across episodes.
- **Subtitles.** Generate with `subtitle_gen`, keep them inside platform-safe zones, and keep any text you add yourself separate from text a video model may have burned in; flag invented burned-in text for re-take rather than covering it.
- **Runtime.** Put the approved `render_runtime` in `edit_decisions`. Never rewrite it to make a render work; if it disagrees with the approved `render_runtime_selection` decision, stop and send the choice back to the `idea` stage.

## Output
Schema-valid `edit_decisions`. Gated: checkpoint `awaiting_human` and **end your turn**.
