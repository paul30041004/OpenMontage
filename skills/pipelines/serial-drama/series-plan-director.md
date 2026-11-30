# Series Plan Director — Serial Drama Pipeline

## When to Use
Second stage. Build the `series_bible`: the series-level source of truth that every episode inherits from.

## Process

1. **Premise and engine.** One-sentence premise. Then the **engine**: the repeatable conflict pattern that can generate more episodes without new inventions. If you cannot state the engine in a sentence, the series will stall.
2. **Conflict units.** Divide the run into `unit_chain` segments (a unit is a conflict that opens, escalates and closes inside its own episode range). Typical unit length is roughly 20-30 episodes in the surveyed projects; for a short batch use the batch as one unit. Each unit names its `closing_payoff`.
3. **Cast with tiers.** `lead`, `support`, `functional`. Keep the number of recurring faces small: every extra face multiplies consistency cost. Give each lead a want and a flaw.
4. **Locations.** A few fixed locations with geography and light by time of day; reuse them.
5. **Rhythm profile.** Propose numbers, with provenance, and let the human accept or change them. Starting points seen in the surveyed projects (treat as unmeasured conventions): first hook within about 5 seconds, a beat at least every 30 seconds, at least one opposed reversal per episode, optional end-on-peak, voiceover share under about 30%, close shots about 45% or more, first major payoff by episode 1. Set `rhythm_profile.status = "proposed"` until accepted, then `"accepted"`. **Checks enforce only accepted values.**
6. **Paywall policy and plan.** Gate placement is a commercial convention, not a law. The surveyed projects place the first gate in roughly episodes 8-12, keep gaps of about five episodes, and avoid more than two gates in the first ten. Offer this as an editable default, place gates on unit seams (`seam_ref`), and ask whether the platform uses gates at all.
7. **Hook mix.** Propose `hook_mix_targets` (emotional, suspense, crisis, information, reversal) as shares; keep reversal hooks scarce. These are tolerances for review, not quotas to chase.

## Cautions
- Most of the surveyed material reflects Chinese vertical-drama practice. Say so; do not present it as Korean market data.
- Do not invent statistics. If you cite a number, state its source or label it as an assumption.

## Output
Schema-valid `series_bible`. Tools: `web_search` for factual claims you intend to commit.

## Gate Reminder (Binding)
Gated stage: checkpoint `awaiting_human`, present the bible and the rhythm profile for acceptance, and **end your turn**.
