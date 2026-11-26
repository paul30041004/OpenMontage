---
name: load-skill
description: Loads an archived skill on demand. Use for narration / voiceover / TTS / 내레이션 / 음성, subtitles·STT, avatar·lip-sync, AI video generation, higgsfield, or when the user names an archived skill (e.g. "/load-skill elevenlabs").
---

# load-skill

Rarely used skills live in `_archive/claude-skills/` so Claude Code does not list them every session.
To use one, **Read `_archive/claude-skills/<name>/SKILL.md`** (and any `references/` it points to), then follow it as if it had been invoked.

If the user passed a name, load that one. Otherwise pick from the table by the task.

| Need | Skills |
|---|---|
| Narration / TTS (내레이션) | `elevenlabs`, `azure-text-to-speech`, `text-to-speech`, `voicestudio` (local, voice clone), `setup-api-key` (ElevenLabs key) |
| Speech-to-text / subtitles | `speech-to-text`, `azure-speech-to-text` |
| Avatar / lip-sync | `heygen`, `avatar-video`, `faceswap`, `agents`, `create-video`, `video-translate` |
| AI video generation | `ai-video-gen`, `ltx2` |
| Higgsfield | `higgsfield-generate`, `higgsfield-brandkit`, `higgsfield-marketplace-cards`, `higgsfield-product-photoshoot`, `higgsfield-soul-id`, `higgsfield-video-explainer`, `higgsfield-websites`, `higgsfield-youtube-thumbnail` |
| Footage / capture | `video-edit`, `video-download`, `video-understand`, `video_toolkit`, `playwright-recording` |
| Dev helpers | `tdd-workflow`, `security-review`, `system-design`, `okf-memory`, `continuous-learning`, `i-have-adhd`, `vercel-composition-patterns`, `vercel-react-best-practices`, `web-design-guidelines`, `tailwind-design-system` |

Inside an OpenMontage pipeline, a tool's `agent_skills` still points at `.agents/skills/<name>/SKILL.md` — read that copy; nothing here changes pipeline behavior.

To make a skill permanent again: `git mv _archive/claude-skills/<name> .claude/skills/<name>`
