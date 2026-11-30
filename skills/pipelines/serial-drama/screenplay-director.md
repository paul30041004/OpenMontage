# Screenplay Director — Serial Drama Pipeline

## When to Use
Fourth stage. Write every episode's script and derive its beat map. A script request alone never produces shots or generation prompts; those belong to `shot_design`.

## Writing rules

- Prefix every section id with its episode id (`EP003-S02`). `script.sections[].start_seconds` and `end_seconds` follow the batch timeline.
- **Show, do not narrate.** Action carries the story; voiceover is capped by the accepted `vo_share_max`.
- Each episode opens with the hook inside the accepted first-hook window and inside the **first three beats**. Escalate, include the accepted number of **opposed reversals** (a turn against the previous direction, set up by a prior clue), pay off, and close on the cliffhanger or irreversible state from the episode plan.
- Write dialogue the way it will be spoken. Keep lines short enough to time reliably.
- Every claim the script makes about the world must exist in the series bible or ledger; add new facts to the ledger, never only to the script.

## Beat map (derive, do not guess)

For each episode build `beat_map.episodes[].beats` with kind, start/end seconds, dialogue characters, voiceover and close-shot flags, then compute `estimated_seconds`, `vo_share`, `close_shot_share` and `hook_beat_index`. Estimate dialogue time with a characters-per-second figure **calibrated for the target language** by timing one real generated line; do not reuse a figure from another language. The estimate must stay within ±15% of the episode target (E-DUR-01).

## Checks to run
E-HOOK-01, E-DUR-01, E-VO-01, E-CLOSE-01, E-REV-01. Failing `craft_default` checks on numbers the human has not accepted are advisory; failing accepted ones go back for revision.

## Output
Schema-valid `script` and `beat_map`. Gated: checkpoint `awaiting_human` and **end your turn**.
