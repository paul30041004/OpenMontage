# Shot QC Director — Serial Drama Pipeline

## When to Use
Ninth stage. Judge the takes and pick the best one per shot. Tools: `shot_qc`, `frame_sampler`, `video_understand`.

## Best-of-N
For each shot with several takes, score every candidate 0-10 on **character consistency** (does the lock phrase hold against the reference sheet?), **spatial consistency** (positions, facing, camera side) and **description fidelity** (does it do the one action asked?). Record scores in `drama_qc_report.candidates` and mark the selected take. Show frames, not impressions.

## Drift checklist (walk it per episode, with evidence)
face, hair, wardrobe layers, props, wet/dirt, injury, light direction, time of day, weather, geography, screen direction, eyeline, camera height, palette, lens feel.

## Known failure patterns (from surveyed field reports; verify on your own takes)
- Identity drifts more with longer clips and head turns well past a three-quarter view.
- Paraphrasing a lock between clips causes drift; restate it verbatim.
- Mood words get averaged into a bland face.
- A full-body rotation turns to mush; use a first/last pair or two clips.
- Two or more distinct failures in one clip usually mean the shot is over-scoped.
- Video models may invent on-screen text or subtitles; flag any text you did not ask for.

## Repair ladder (cheapest first)
reroll → edit the prompt's owning row → change or tighten a reference → split the shot → redesign the beat. After three failed takes of one shot, stop editing its prompt.

## Findings
Each finding has an id, severity, evidence (a frame time, a quote, a measurement), owner stage and `rule_tier`. Declare anything you could not check in `checks_skipped`. Verdicts: `APPROVE`, `APPROVE_WITH_NOTES`, `REVISE` (send back to the owner stage), `PROVISIONAL`.

## Output
Schema-valid `drama_qc_report` with `scope: "episode"`.
