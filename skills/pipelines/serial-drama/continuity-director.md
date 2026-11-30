# Continuity Director — Serial Drama Pipeline

## When to Use
Fifth stage. Build the `continuity_ledger` that keeps faces, places, props and facts stable across episodes. Everything downstream (prompts, takes, review) reads from it.

## Process

1. **Entity reconcile.** Extract characters, locations and props from the script. For each, propose *link to an existing record* or *new*, with a confidence, and have the human confirm the uncertain ones. Never let a near-duplicate create a second version of one person.
2. **Identity string** per character (30-50 words), pasted verbatim into every prompt: demographic anchor (age as one number), two or three face-structure facts, exactly one checkable landmark, a hair spec, a wardrobe anchor last. **Forbidden inside it**: mood adjectives, camera words, celebrity lookalikes, age ranges, negatives or "same as reference", and anything that changes during the story.
3. **Locks** only for constant visible facts. State (wet, dirty, injured, a different coat) goes in `state_variants` and `deltas`, never in a lock.
4. **State variants / personas.** Group visual variants of one person (outfit, age, injury) with valid episode ranges.
5. **Deltas.** Every state change records before, after, cause, the first episode it applies to and the affected shots.
6. **Props.** Mark single-instance props: one object, one count, one holder, one state at a time.
7. **Foreshadow and debts.** Each planted item has a planned payoff episode; mark `open`, `paid` or `overdue`.
8. **Knowledge.** Track `author_truth` separately from `reader_known`.
9. **Locations.** Fixed geography, light by time of day and reference views (a multi-view panorama or plate set).
10. **Reference assets.** Generate character sheets (front, three-quarter, profile, back, plus a small expression row) and location plates with the image tools; one character per sheet; keep a neutral background. Save under `projects/<id>/assets/anchors/` and list them in `reference_asset_ids`.

Derived views (summaries, cards) are regenerated from the ledger; do not edit them by hand.

## Checks to run
CON-LOCK-01 (lock phrases are verbatim where used), CON-PROP-01, CON-DEAD-01 (dead characters do not return without a recorded reversal), CON-FORE-01.

## Output
Schema-valid `continuity_ledger`. Gated: checkpoint `awaiting_human` (identity strings and sheets need approval) and **end your turn**.
