# Pilot Director — Serial Drama Pipeline

## When to Use
Seventh stage and the first time money is spent. Generate **one pilot clip** before any batch.

## Choose the pilot shot
The single hardest shot of the batch: a clear face, a spoken line, a motivated camera move and a handled prop, using the lead's identity string and reference sheet. If the pilot passes, easier shots are likely to pass; if it fails, you learn it for the price of one clip.

## Before generating (Decision Communication Contract)
Read the selected tool's Layer 3 skill, then announce: exact tool, provider, model, why chosen, that this is a sample, the expected cost and the expected wait. Present provider options with tradeoffs and let the user choose. Record the approved spend in `production_state.spend`. If the provider is blocked, stop and escalate; do not substitute.

## Review
Compare the take with its paper render: identity (does the lock phrase hold?), action, camera, dialogue timing, audio and any text or subtitle the model invented. Record a `drama_qc_report` with `scope: "pilot"`, evidence per finding and a verdict. Independently transcribe any generated speech before trusting it.

## Decide
- **Approve** → set `production_state.pilot.status = "approved"` with the report reference. This unlocks `assets`.
- **Revise** → fix the owning artifact (prompt, reference, lock) and re-run the pilot with approval.
- After three failed pilots, stop editing prompts and revisit shot design or the model choice with the user.

## Output
Schema-valid `asset_manifest` (one asset), `drama_qc_report` and `production_state`. Gated: checkpoint `awaiting_human` and **end your turn**.
