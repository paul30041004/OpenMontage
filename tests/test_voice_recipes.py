import re

from voice_recipes.build import score, target_f0
from voice_recipes.recipes import RECIPES


def test_recipes_are_well_formed():
    assert len(RECIPES) == 100 and len({r.id for r in RECIPES}) == 100
    for r in RECIPES:
        assert not re.search(r"[가-힣]", r.control), r.id      # controls are English only
        assert not re.search(r"[0-9A-Za-z]", r.text), r.id     # anchor scripts are plain Hangul
        assert 1.5 <= r.cfg <= 2.5, r.id


def test_target_pitch_follows_the_description():
    assert target_f0("Little Korean girl around seven") == 290
    assert target_f0("Korean woman with a husky smoky low voice") == 175
    assert target_f0("Powerful deep male trailer voice, commanding") == 100
    assert target_f0("Stern Korean man, loud and commanding") == 170


def test_score_prefers_matching_pitch_and_rejects_misreads():
    base = {"ratio": 1.0, "seconds": 8.0, "max_gap": 0.3, "peak": 0.5}
    deep = "Middle-aged Korean man with a deep, resonant baritone"
    assert score({**base, "f0": 105}, deep) > score({**base, "f0": 180}, deep)
    assert score({**base, "f0": 105, "ratio": 0.7}, deep) == -1.0
