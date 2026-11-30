# Episode Plan Director — Serial Drama Pipeline

## When to Use
Third stage. Turn the series bible into a plan for each episode of this batch.

## Cutting rule
Cut episodes at **irreversible state changes** and by payoff density, never by chapter or word count. If a source chapter holds three payoffs, it may become several episodes; if it holds none, fold it into a neighbor. Every episode must end somewhere the story cannot return from.

## Per episode (fill every field)

- `entry_state`, `exit_state` (irreversible), `handoff_state` (what the next episode inherits), `outgoing_pressure`.
- `recap`: a short opening tie to the previous episode when the series is binge-watched; the first episode of a batch recaps the previous batch's handoff.
- `hook`: type, description and how soon it lands. `cliffhanger`: a next-step question or an irreversible cost, not just noise.
- `paywall_flag`: only on seams the series bible allows.
- `conflict_signature`: `pressure_pattern` and `resolution_pattern`. **Three adjacent episodes must not share both.** Rotate `reversal_tag` the same way.
- `debts_opened` / `debts_paid`: every resolved item leaves a debt paid in a named later episode; do not leave debts without a payoff episode.

## Opening episodes
The first three episodes should deliver the setup, the core conflict and the series-level question, and introduce the protagonist. The first major payoff arrives no later than the episode the accepted rhythm profile names.

## Continuation
"Continue N more episodes" means: read the last `handoff_state`, the open debts and the `continuity_ledger`, then plan forward from there. Never restart from the premise.

## Checks to run (record in your self-review)
E-STATE-01, E-SIG-01, debt coverage, hook mix versus `hook_mix_targets` (within tolerance), paywall placement versus `paywall_plan`.

## Output
Schema-valid `episode_plan`. Gated: checkpoint `awaiting_human` and **end your turn**.
