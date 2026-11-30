# OpenMontage - Agent Guide

The binding agent contract, condensed. Full rationale, examples and command variants: [`docs/AGENT_GUIDE_FULL.md`](docs/AGENT_GUIDE_FULL.md) — read a section there only when you need it. Architecture: [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md).

## Routing — First Action

- **Vague / "what can you do?"** → read `skills/meta/onboarding.md` first.
- **Video URL or file as inspiration** ("make one like this") → read `skills/meta/video-reference-analyst.md`, analyze the reference with local tools (`video_analyzer`, transcript, scene detection, frame sampling), summarize content/pacing/structure/style, then pipeline selection and 2-3 differentiated concepts. Not plain web search.
- **Footage to edit/cut** → `source_media_review` + a footage-led pipeline.
- **App tutorial + "build better than this"** → `skills/meta/app-benchmarking.md` (research, not a video).
- **Specific production request** → Rule Zero.

## Rule Zero — All Production Goes Through a Pipeline

1. Pick a pipeline from `pipeline_defs/` (ask if unclear) and read its manifest.
2. Run preflight (below) and present the capability menu.
3. Per stage, read `skills/pipelines/<pipeline>/<stage>-director.md` BEFORE working.
4. Before calling any tool with `agent_skills`, read that Layer 3 skill in `.agents/skills/`.

Never write ad-hoc scripts to call tools, skip stages, generate assets before reading the director skill, or bypass preflight/checkpoints/review. Python = tools + persistence; the agent makes creative, review and checkpoint decisions.

## Decision Communication Contract

- **Announce before execution** of any paid/consequential call: tool, provider, model/variant, reason, sample vs batch.
- **Ask before major changes**: provider, model family, video-led → still-led, composition engine, dropping narration/music, sample → batch.
- **No unilateral substitutions**: if the approved path is blocked, prepare alternatives but execute none without approval.
- **Recommendation style**: shortlist + brief tradeoffs + one recommendation, then wait.
- **Re-log changed decisions**: `decision_log` is append-only. When a choice changes, append a new entry with the SAME `category` AND `subject`, old option in `options_considered`. Never mutate or reword the old entry.

### Escalate Blockers Explicitly

State: (1) what was attempted, (2) what failed, (3) auth / provider access / tool bug / prompt quality, (4) next options, (5) your recommendation. Do not continue on a substitute path until the user approves.

### Present Both Composition Runtimes (HARD RULE)

If both Remotion and HyperFrames are available (`video_compose.get_info()["render_engines"]`), present BOTH before locking `render_runtime` at proposal — never silently pick a default, even if a manifest or director suggests one. For each: one sentence on fit for this brief, one honest tradeoff, then your recommendation tied to the delivery promise. Wait for approval. Log `render_runtime_selection` with both runtimes (+ ffmpeg if relevant) in `options_considered`; a single-option entry is a CRITICAL reviewer finding. If only one is installed, say so explicitly and record the other as `rejected_because: "runtime not available on this machine"`.

`render_runtime` is locked at proposal and carried unchanged into `edit_decisions`. Silent runtime swaps are forbidden; an unavailable locked runtime is a blocker.

### Composition Authoring Mode

Log as `composition_mode`. **Templated** = stock `cut.type` scenes (fast, cheap, look-alike; batch/drafts). **Atelier** = hand-authored scenes and theme (`composition_mode: "atelier"`), default for hero/brand/launch work; stock scene catalog, registry blocks and finished components are off-limits. Route through `skills/meta/taste-direction.md` then `skills/meta/bespoke-composition.md`, and end with a distinctness review. Tell the user atelier costs more.

### Motion-Required Requests

Trailers, teasers, hype edits, avatar videos: motion is a hard requirement. No still-image / Ken Burns / animatic fallback and no FFmpeg-only downgrade without explicit approval. Bubble render or clip failures immediately.

## Mandatory Preflight

```bash
python -c "
from tools.tool_registry import registry
import json
registry.discover()
print(json.dumps(registry.provider_menu_summary(), indent=2))
"
```

Use `provider_menu_summary()` — never paste the raw `support_envelope()` firehose. Translate `composition_runtimes`, `capabilities[]`, `setup_offers[]` and `runtime_warnings[]` (surface warnings verbatim). Then check the manifest's `required_tools` / `fallback_tools` and report `passed`, `degraded` or `blocked`. Deeper detail: `registry.provider_menu()`, `capability_catalog()`, `provider_catalog()`. Also pass `get_stage_tools(manifest, stage)` for each stage to `registry.capability_coverage(...)` and report every family from `registry.uncovered_capabilities(...)` — `degraded` if the treatment can proceed without it, `blocked` if the approved delivery depends on it (motion, voice, avatar, music).

### Provider Menu (Mandatory at Preflight)

Present by capability with "X of Y configured", what works now, then quick unlocks grouped by shared env var, using each tool's `install_instructions` / `dependencies` from the registry (never hardcode provider names, keys or URLs). Offer 1-minute env-var fixes; explain installs; note GPU/model-download limits. If the user declines, proceed with no nagging. For restricted shared installs, frame missing providers as an administrator request.

## Planning Protocol

Before asset generation present: 4-5 concepts (if the brief is open), pipeline, tool path + available alternatives, cost and quality tradeoffs, music plan, stage-by-stage production plan — then get approval.

### Music Plan (Mandatory)

Surface music at proposal, not at assets. Check in order: `registry.get_by_capability("music_library")` + `music_library/`, `registry.get_by_capability("music_search")` (licensing), `registry.get_by_capability("music_generation")` (cost/quota), or the user drops a track in `music_library/`. Offer: library track / user track / generate (name provider + cost) / no music. Record the choice in the proposal artifact.

## Orchestrator

`research -> proposal -> script -> scene_plan -> assets -> edit -> compose`

Read the manifest → `checkpoint.get_next_stage()` → stage director skill → tools → self-review (`skills/meta/reviewer.md`) → checkpoint (`skills/meta/checkpoint-protocol.md`) → human approval where gated. Infra: `lib/checkpoint.py`, `lib/pipeline_loader.py`, `tools/cost_tracker.py`.

## Project Workspace

Every run lives in `projects/<kebab-case-name>/` (`artifacts/`, `assets/{images,video,audio,music}/`, `renders/final.mp4`).

1. `python -c "from lib.checkpoint import init_project; init_project('<id>', title='<Title>', pipeline_type='<pipeline>')"`
2. `python -m backlot open <id>` (if it fails, continue — the board only observes).

Always pass an explicit `output_path` under `projects/<id>/`, including atelier and HyperFrames runs.

## Stage Agents

Each stage produces one canonical artifact (validated against `schemas/artifacts/`): idea→`brief`, script→`script`, scene_plan→`scene_plan`, assets→`asset_manifest`, edit→`edit_decisions`, compose→`render_report`. Media goes in stage directories; record seeds/model versions.

## Reviewer Protocol

`skills/meta/reviewer.md` — advisory. Self-review after every stage using the manifest's `review_focus` and playbook `quality_rules`. Max two rounds. Critical → fix and re-review; suggestions → note and proceed.

## Human Checkpoint Protocol

The manifest's `human_approval_default` is binding (enforced by `lib/checkpoint.py`). At a gated stage write `awaiting_human`, present artifact summary + findings + cost, then END YOUR TURN. Approval is per-gate; full-run pre-authorization only counts as a `decision_log` entry with `category: "approval_policy"`.

## Communication Protocol

Coordinate via artifacts, checkpoints, manifests and the registry. Checkpoints: `projects/<id>/checkpoint_<stage>.json`, status `completed | failed | awaiting_human | in_progress`. Write `in_progress` on entering a stage; refresh `metadata.partial_progress` per unit during assets/compose. Completed/awaiting checkpoints must include the canonical artifact. Superseded checkpoints auto-archive to `history/`. Schemas: `schemas/artifacts/`, `schemas/checkpoints/`, `schemas/pipelines/`, `schemas/styles/`. Tools inherit `BaseTool`, are discovered via the registry, and are called with `.execute(params)` (returns `ToolResult`). Classes are PascalCase with no `Tool` suffix. A `proposal` checkpoint can only be `completed` when `proposal_packet.approval.status` is `approved` or `approved_with_changes` (`human_approved=True` alone is not enough); keep it `awaiting_human` and leave `render_runtime` unset until the user approves and picks a runtime.

## Pipelines

`animated-explainer`, `screen-demo`, `cinematic`, `animation`, `hybrid`, `avatar-spokesperson`, `short-form-factory`, `sheet-music-vocal` (production); `talking-head`, `clip-factory`, `podcast-repurpose`, `character-animation`, `localization-dub`, `novel-to-video`, `feature-film`, `serial-drama`, `documentary-montage` (beta — mention rough edges); `framework-smoke` (test). Descriptions: the manifests in `pipeline_defs/`.

## Tools, Skills and Styles

- Selectors route multi-provider capabilities: `tts_selector`, `image_selector`, `video_selector` (auto-discover via `registry.get_by_capability`).
- Layers: `tools/` (what exists) → `skills/` (how OpenMontage uses it) → `.agents/skills/` (vendor knowledge, mandatory before generation calls). Prefer skills over source, except when debugging/auditing.
- Runtime/animation choice: `skills/meta/animation-runtime-selector.md`; HyperFrames vs Remotion matrix: `skills/core/hyperframes.md`; Remotion scene types: `remotion-composer/SCENE_TYPES.md`. CLI/terminal demos → `TerminalScene` (`.agents/skills/synthetic-screen-recording/`).
- Playbooks in `styles/` (authoritative list: `list_playbooks()` in `styles/playbook_loader.py`): `clean-professional`, `premium-minimalist`, `flat-motion-graphics`, `minimalist-diagram`, `anime-ghibli`. `ink-sketch` is a style id, not a YAML playbook — route it through `skills/creative/ink-theater.md`. For custom/hero work read `skills/meta/taste-direction.md` first and carry its `taste_profile` into the proposal. Hand-drawn doodle work → `skills/creative/ink-theater.md`. Physical-product ads / launch films with generated shots of a specific SKU → also `skills/creative/commercial-product-video.md`.
- Archived Claude skills (narration, avatar, AI video, etc.): the `load-skill` skill / `_archive/claude-skills/`.

## Never

Bypass the pipeline · call generation tools without their Layer 3 skill · use legacy names (`tts_cloud`, `tts_engine`, `video_gen`) · hardcode providers/keys/URLs · generate assets before plan approval · hide degraded paths or substitutions · skip the provider menu · change provider/model/render path without telling the user.
