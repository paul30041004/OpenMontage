# Series Review Director — Serial Drama Pipeline

## When to Use
Thirteenth stage. Review the batch as a series, not as a pile of episodes. Read the rendered episodes (sample frames and the transcript), the continuity ledger and the episode plan.

## Series-level checks
- **CON-DEAD-01** — no character marked dead speaks or appears later without a recorded reversal.
- **CON-FORE-01** — no planted item is overdue; every debt opened is paid in its named episode or carried forward explicitly.
- **E-SIG-01** — no three adjacent episodes share a conflict signature.
- **Hook mix** — actual hook types versus `hook_mix_targets`, within tolerance.
- **Paywall placement** — gates sit where `paywall_plan` says and respect `paywall_policy`.
- **Continuity locks and props** — spot-check CON-LOCK-01 and CON-PROP-01 across episodes.
- **Handoffs** — each episode's `exit_state` matches the next episode's `entry_state`.

## Findings and verdict
Every finding has evidence (episode id, time, quote), an owner stage and a `rule_tier`. Structural findings block; craft findings on numbers the human did not accept are advisory. Declare checks you could not run in `checks_skipped`. A `REVISE` verdict names the stage to send back to and the episodes affected; regenerate only stale or affected shots.

## Output
Schema-valid `drama_qc_report` with `scope: "series"`. Gated: checkpoint `awaiting_human` and **end your turn**.
