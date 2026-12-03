"""Review-curator script builder: numbers come only from sourced research, Korean particles and readings are right."""

from review_curator import research as R, script as S


def research():
    def spec(v):
        return {"value": v, "src": "https://example.com/spec"}
    return {
        "category": "드라이기", "budget_label": "5만 원대", "basis_label": "공개 리뷰", "sources_read": 12,
        "products": [
            {"key": "A", "short": "JMW", "tts_short": "제이엠더블유", "name": "JMW 드라이기", "model": "M1",
             "specs": {"weight_g": spec(480), "wind_mps": spec(21.0)},
             "complaints": [{"chip": "무거움", "say": "무게감", "sources": 5, "urls": ["u"]},
                            {"chip": "부피", "say": "부피", "sources": 3, "urls": ["u"]}]},
            {"key": "B", "short": "샤오미", "name": "샤오미 드라이기", "model": "H1",
             "specs": {"weight_g": spec(360), "wind_mps": spec(20.0)},
             "complaints": [{"chip": "AS 불편", "say": "국내 AS", "sources": 4, "urls": ["u"]}]},
        ],
        "checklist": [{"label": "가벼움", "say": "가벼움", "winner": "B", "basis": "weight_g"},
                      {"label": "국내 AS", "say": "국내 AS", "winner": "A", "basis": "u"}],
        "for_whom": {"A": "오래 쓰고 싶은 분", "B": "가벼운 걸 원하는 분"},
        "disclosure": {"video": "광고", "comment": "수수료"},
    }


def test_readings_and_particles():
    assert S.num_ko(480) == "사백팔십" and S.num_ko(110000) == "십일만" and S.num_ko(2.5) == "이 점 오"
    assert S.josa("샤오미", "이/가") == "가" and S.josa("무게감", "과/와") == "과" and S.josa("제이엠더블유", "은/는") == "는"


def test_build_picks_felt_spec_and_aligns_text():
    sc = S.build(research())
    beats = {b["id"]: b for b in sc["beats"]}
    assert list(beats) == ["hook", "spec", "cons", "check", "verdict"]
    assert "공개 리뷰 12건" in beats["hook"]["narration"] and "십이 건" in beats["hook"]["tts"]
    spec = beats["spec"]
    assert spec["screen"]["label"] == "무게" and spec["screen"]["winner"] == "B"  # 25% gap beats a 5% wind gap
    assert "120g 더 가볍습니다" in spec["narration"] and "백이십 그램" in spec["tts"] and "JMW" not in spec["tts"]
    assert "무게감과 부피" in beats["cons"]["narration"]
    # cues point into the spoken text at the brand name
    assert spec["tts"][spec["cues"]["b"]:].startswith("샤오미")
    assert beats["verdict"]["narration"].startswith("마지막으로, 결론입니다. 오래 쓰고 싶은 분이라면 JMW")


def test_validate_flags_unsourced_numbers():
    r = research()
    r["products"][0]["specs"]["weight_g"]["src"] = ""
    r["sources_read"] = 0
    bad = R.validate(r)
    assert any("weight_g" in b for b in bad) and any("sources_read" in b for b in bad)


def test_ingest_counts_reviews(tmp_path):
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / "A_reviews.txt").write_text("너무 무거워요\n\n바람이 세요\n\n무게가 좀 있어요. 팔 아파요", encoding="utf-8")
    r = R.ingest(tmp_path, research())
    a = r["products"][0]
    assert a["review_sample"]["count"] == 3
    heavy = next(t for t in a["complaints"] if t["chip"] == "무거움")
    assert heavy["sources"] == 2 and heavy["basis"] == "리뷰 3건 중 2건"


def test_review_voice_is_locked():
    from review_curator.produce import VOICE, locked_anchor
    assert VOICE["key"] == "review_honest"
    assert locked_anchor().endswith("review_curator/voice/review_honest.wav")
