# Publish Director — Serial Drama Pipeline

## When to Use
Final stage. Package the approved episodes.

## Rules
- Package only episodes whose series review is approved; list excluded episodes with reasons.
- Keep the order, titles and `paywall_flag` from the episode plan. Per-episode metadata: title, description, episode number, duration, language, subtitle tracks.
- Use `export_bundle` for a portable package when useful. **Never upload anywhere without explicit approval** for each destination.
- Record what was produced, where the files are and what was not done in a schema-valid `publish_log`.
- Hand the batch's `series_bible` and `continuity_ledger` forward: they are the starting point of the next batch.

## Gate Reminder (Binding)
Gated stage: checkpoint `awaiting_human` and **end your turn**.
