"""freesound_music drops non-commercial licenses by default."""

import pytest

from tools.audio.freesound_music import FreesoundMusic


@pytest.mark.parametrize("lic, ok", [
    ("http://creativecommons.org/publicdomain/zero/1.0/", True),
    ("https://creativecommons.org/licenses/by/4.0/", True),
    ("Attribution", True),
    ("Creative Commons 0", True),
    ("http://creativecommons.org/licenses/by-nc/3.0/", False),
    ("Attribution NonCommercial", False),
    ("http://creativecommons.org/licenses/sampling+/1.0/", False),
    (None, False),
])
def test_commercial_ok(lic, ok):
    assert FreesoundMusic.commercial_ok(lic) is ok


def test_commercial_only_is_on_by_default():
    schema = FreesoundMusic.input_schema["properties"]["commercial_only"]
    assert schema["default"] is True
