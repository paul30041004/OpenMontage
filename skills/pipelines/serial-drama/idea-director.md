# Idea Director — Serial Drama Pipeline

## When to Use
First stage. Turn "make me a serialized AI drama" into an explicit brief: what the series is, what this batch produces, what it may cost and what is still missing.

## Intake (ask only what the request leaves open)

1. **Source and rights**: original idea, outline, or an existing novel/script? Who owns it, and may it be adapted? Never proceed on a source whose rights are unclear.
2. **Format**: aspect ratio (9:16 vertical is the usual default for serial micro-drama, 16:9 is supported), language, episode length range, number of episodes in this batch (8-20 is typical) and the long-run target.
3. **Platform and audience**: where episodes will run and who watches. If the user cites a market, treat any numbers as theirs; surveyed rhythm and paywall conventions are not market data for that market.
4. **Money**: accounts, covered work and an approved budget. Record whether the user accepted an estimate or a ceiling.
5. **Providers and voices**: what video, image and voice providers the user wants or already has. Cloned voices must be the user's own voice or licensed; never clone a real third party without their consent.
6. **Missing capabilities**: anything the plan needs that the machine cannot do yet. Surface it now.

## Runtime Selection (MANDATORY — present both runtimes)

Decide `render_runtime` (`remotion` or `hyperframes`) with the user before locking the plan. Per AGENT_GUIDE.md → "Present Both Composition Runtimes (HARD RULE)", check `video_compose.get_info()["render_engines"]`; when both Remotion and HyperFrames (`hyperframes_compose`) are available, **present both** with one sentence each on what it is best at for *this* series and one honest tradeoff, give a recommendation and its basis, and wait for approval. For a long batch of vertical episodes, HyperFrames suits hand-authored caption and overlay systems; Remotion suits ready-made scene components. Whether either holds up across many episodes in one render is unverified on a given machine — say so and propose per-episode rendering. Log a `render_runtime_selection` decision in `decision_log` with BOTH runtimes in `options_considered`; if only one is installed, say that and record the other as `rejected_because: "runtime not available on this machine"`.

Also log `pipeline_selection`, `provider_selection` and `budget_tradeoff` decisions.

## Output

A schema-valid `brief` plus `decision_log`. Put these in `brief.metadata`: `series_intent`, `source_and_rights`, `batch_size`, `format`, `spend_authority`, `provider_shortlist`, `voice_policy`, `missing_capabilities`, `fallback_policy`, and `paid_generation_gate: "pilot-first"`.

## Gate Reminder (Binding)
This stage gates on human approval. After review passes, checkpoint with `status="awaiting_human"`, present the summary and **end your turn**. Approval is per gate.
