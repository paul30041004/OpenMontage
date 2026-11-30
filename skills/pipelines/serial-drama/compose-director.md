# Compose Director — Serial Drama Pipeline

## When to Use
Twelfth stage. Render each episode to its final file.

## Runtime Routing (read first)

Route by `edit_decisions.render_runtime`, locked at the `idea` stage and recorded as the `render_runtime_selection` decision:

- `hyperframes` → render through `video_compose`'s HyperFrames route (`hyperframes_compose`); confirm the runtime first with `operation="doctor"`.
- `remotion` → render through `video_compose`.

Never rewrite `render_runtime` in `edit_decisions` to make a render work. If it disagrees with the approved decision, stop: surface it to the user, send the choice back to the `idea` stage, append a corrected `render_runtime_selection` entry, then resume.

## Rendering
- **Render per episode.** One render per episode file; do not assume a whole batch renders in one pass. For a combined season cut, use `longform_scene_assembler` and `chunk_render` and verify the result on this machine before promising it.
- On Apple Silicon, `videotoolbox_encoder` can speed encoding; verify output quality.
- **Verify every episode** with ffprobe: streams, duration against the target, aspect ratio and frame rate. Record a schema-valid `render_report`; a failed episode is reported, not silently skipped.

## Output
Schema-valid `render_report`. Not gated by default; escalate any render failure with the blocker structure from AGENT_GUIDE.md.
