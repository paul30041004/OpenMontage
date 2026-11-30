# Serial-drama pipeline — source survey and provenance

The `serial-drama` pipeline (`pipeline_defs/serial-drama.yaml`) was designed from a survey of the open-source projects collected in
<https://github.com/ken-fs/awesome-ai-micro-drama> (218 entries, 180 repositories at survey time, November 2026).

## Method and limits

- Licenses were read from the GitHub API for every repository. Only **MIT, Apache-2.0, MIT-0 and CC-BY-4.0**, non-archived, repositories were analyzed. This repository is AGPL-3.0; those licenses can be combined with it. Projects under non-commercial, source-available, custom, or missing licenses (`CC-BY-NC*`, `Elastic-2.0`, `PolyForm-Noncommercial`, `NOASSERTION`, none) were **not analyzed**, and AGPL/GPL projects were not mined for code.
- Analysis read READMEs and selected docs/skill files through the GitHub API. Nothing was cloned or executed. The depth varies by project and several conclusions rest on README claims only; the agent reports marked such cases.
- **No source code was copied.** Patterns (stage order, artifact structure, check ideas) were re-expressed in this repository's own wording, schemas and numbers. Numeric defaults (hook timing, beat spacing, paywall density, hook mix) are **author conventions or self-reported figures from those projects, largely unmeasured**, and are exposed as editable starting points that a human must accept.
- Excluded on purpose: `Shanyin-ai/shanyin-screenwriting-master` (MIT plus extra attribution/no-resale conditions) and `gnipbao/story-to-handdrawn-video` (vendored third-party style data) pending a legal check.

## What each group contributed (ideas, not code)

| Pattern in this pipeline | Surveyed projects (all MIT or Apache-2.0) |
|---|---|
| Series layer with inherit/override, persona and state variants | LumenX (alibaba/lumenx, design doc), AIComicBuilder, LocalMiniDrama |
| Entity reconcile and shot readiness gate | LumenX, Jellyfish |
| Reference selection and best-of-N consistency judging | ViMax |
| Last-frame chaining, fragment budget, speech-length lint, opening shot | printfilm, open-ai-canvas, LocalMiniDrama, TapCanvas |
| Stale propagation, pilot-first, approval before paid generation | printfilm, suihe1/short-drama-production, zenstory-ai/drama-skills |
| Accepted rhythm profile, review finding format, continuity locks and delta records | zenstory-ai/drama-skills |
| Hook-in-first-beats gate, derived and audited timing | eternityspring/shuohao-skills |
| Conflict-signature anti-repeat, single-instance prop lock, tension curve | lixiaoxiao9888-create/manju-laoli-skill |
| Series-level ledgers and machine-checked series rules | lixiaoxiao9888-create/short-drama-factory, 0xsline/short-drama, zenstory-ai/oh-story-claudecode |
| Debt ledger, episode act-outs | jtydhr88/screenwriting-skills |
| Shot-prompt lock, identity-string and drift checklists, repair ladder | wuwangzhang1216/DirectorSKILL, jijiutong/ai-visual-director, Emily2040/seedance-2.0, phileiny/h3-storyboard-skill |
| Role-tagged references and usage tags | jijiutong/ai-visual-director, liyue-aigc/seedance-2-5-video-director |
| Failure triage | lcy362/agnes-video-generator |
| Voice-bank, dialogue, ambience, dubbing and draft-export ideas (not yet built) | GPT-SoVITS, MOSS-TTSD, MMAudio, InfiniteTalk, VideoLingo, SmartSub, pyJianYingDraft, VectCutAPI, capcut-mate |

## Status of this version (0.1)

Shipped: pipeline manifest, eight artifact schemas, fifteen director skills and contract tests. **Not shipped**: deterministic checker tools (hook gate, duration lint, lock-phrase check, hash and stale propagation, foreshadow and dead-character checks), a per-character voice-bank tool, multi-speaker dialogue TTS, ambience/SFX generation, subtitle localization and editor-draft export. Those checks are performed by the agent following the skills until tools exist. Before integrating any listed project as a tool, re-verify its license, its model-weight terms and its Apple Silicon support.
