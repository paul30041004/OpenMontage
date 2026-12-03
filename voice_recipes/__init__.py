"""100 VoxCPM2 voice recipes: designed voices with verified anchor samples.

Each recipe is an English control instruction (who / texture / delivery / scene, the form the
VoxCPM2 docs recommend) plus a Korean anchor script of about ten seconds. ``build`` renders
several takes per recipe in one long-lived model process, transcribes and measures them,
keeps the best take as the anchor, and writes a manifest that voice_library_tts can clone from
(reference + continuation with the exact anchor transcript).
"""
