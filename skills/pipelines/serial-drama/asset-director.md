# Asset Director — Serial Drama Pipeline

## When to Use
Eighth stage. Generate the batch's takes after the pilot is approved (SPEND-01).

## Rules

1. **Generate only ready, non-stale shots.** `readiness.ready` must be true and no upstream artifact may be stale (STALE-01). Skip the rest and report why.
2. **Read the Layer 3 skill** of every generation tool before writing prompts.
3. **Announce before each batch**: tool, provider, model, number of shots, takes per shot, total expected cost, expected wait. Batches and retries need approval inside the `production_state.spend` envelope.
4. **Plan for rerolls.** Surveyed practitioners report needing several takes per final shot. Treat that as a planning input, state your assumption, and track the real reroll count per shot instead of assuming a success rate.
5. **Chain frames** where `first_frame_source` says so: the accepted last frame of the previous shot becomes the next shot's first frame.
6. **Log each take**: shot id, provider, model, parameters, reference ids, reroll count and, where the provider returns one, the seed (meaningful only within that clip).
7. **Record hashes.** Write each artifact's hash and `depends_on` into `production_state` so later changes mark dependents stale.
8. **Long waits are normal and variable.** Submit independent shots together where the provider allows it, poll without resubmitting, and never retry before the failure class is known (see the executive producer's triage). Write an `in_progress` checkpoint after each finished shot group.

## Output
Schema-valid `asset_manifest` and `production_state`. Gated: checkpoint `awaiting_human` and **end your turn**.
