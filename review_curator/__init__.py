"""Review-curator shorts: two products in, a sourced 60-second comparison short out.

research.json (specs and review themes, every number with a source URL)
  -> script.json (hook / spec / cons / check / verdict beats, built by rule from research only)
  -> audio/*.wav + transcripts (voice_library_tts, transcriber for timing)
  -> props.json -> Remotion 1080x1920 render -> exports (title, description, pinned comment).

Run with ``python -m review_curator --help`` from the OpenMontage repo root.
"""
