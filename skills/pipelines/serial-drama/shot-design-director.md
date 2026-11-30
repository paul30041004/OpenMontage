# Shot Design Director — Serial Drama Pipeline

## When to Use
Sixth stage. Turn beats into **paper-validated shot rows** before any paid generation. Read the generation tool's Layer 3 skill (`agent_skills`) before writing model-specific wording; the model notes below are perishable snapshots.

## Row rules (`shot_table`)

- **One primary action per shot.** Other subjects idle with small business. Never write "hold" or "nothing moves"; that produces mannequins.
- Face beats per shot: at most 2-3 (SHOT-BEAT-01). More beats are silently dropped by video models.
- Positions are anchored to **landmarks**, never to the previous shot. Record `camera.side`; a reaction shot sits on the side of what is reacted to. Fill `eyeline`.
- Body order when you render the prompt: camera, action and expression, position change, audio, then the **lock line** that repeats identity strings, light, each person's position and facing, and camera side in the same words as the first shot of the scene.
- Do not restate what the input frame already fixes; in image-to-video describe change, not appearance.
- Describe an expression by its end state, not by an emotion word; avoid idioms (they render literally) and put exclusions in a negative field if the model has one, otherwise state positive facts.
- Dialogue: a spoken line takes screen time and can squeeze neighbors; keep one dialogue setup per clip. Lint speech length against the clip with the language's calibrated characters-per-second.

## References
Each reference has a `role` (character sheet, scene plate, prop card, first/last frame, previous clip, style), a `usage_tag` (`video_asset`, `consistency_asset`, `display_asset`), a `scope` (what it locks) and `exclusions` (what it must not contribute). **Display and marketing boards never serve as video references.** When a model's reference cap forces cuts, keep character before scene before master board before first/last frames before props.

## Chaining and limits
Set `first_frame_source` (`previous_shot_tail` chains the accepted last frame of the previous shot). Respect the target model's maximum clip length (`model_target.max_duration_seconds`); split longer actions into fragments. Do not use a seed to carry identity across clips; seeds are meaningful only within one clip.

## Paper render and readiness (SHOT-READY-01)
Before any paid take, render the row to a prompt on paper and check it: empty cells or "as before" mean the row is not ready. Set `readiness` honestly and list `blockers`. Also fill `scene_plan` for compatibility with downstream tools.

## Output
Schema-valid `shot_table` and `scene_plan`. Gated: checkpoint `awaiting_human` and **end your turn**. No paid generation happens in this stage.
