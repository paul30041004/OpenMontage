"""research.json: what the short is allowed to say.

Every number shown or spoken comes from here and carries a source. Two ways in:
  - an agent (or a person) fills research.json from public pages, citing a URL per field;
  - ``ingest`` counts themes in review text pasted from a product page
    (inputs/<KEY>_reviews.txt, one review per paragraph), so "N건 중 M건" is a real count.

Shape:
{"category": "드라이기", "budget_label": "5만 원대", "basis_label": "공개 리뷰·후기", "sources_read": 14,
 "products": [{"key": "A", "short": "JMW", "tts_short": "제이엠더블유", "name": "...", "model": "...",
               "price_krw": {"low": 49000, "high": 59000, "src": "url"},
               "specs": {"weight_g": {"value": 430, "src": "url"}, ...},
               "praise": [{"chip": "바람 셈", "say": "강한 바람", "sources": 5, "urls": []}],
               "complaints": [{"chip": "무거움", "say": "무게감", "sources": 6, "urls": []}]}],
 "checklist": [{"label": "가벼움·휴대성", "winner": "B", "basis": "weight_g"}],
 "for_whom": {"A": "고장 걱정 없이 오래 쓰고 싶은 분", "B": "가볍고 작은 걸 원하는 분"},
 "disclosure": {"video": "...", "comment": "..."}}
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

# spec key -> (screen label, unit, which way is better)
SPECS = {
    "weight_g": ("무게", "g", "low"),
    "wind_mps": ("풍속", "m/s", "high"),
    "rpm": ("모터 회전수", "rpm", "high"),
    "power_w": ("소비전력", "W", "none"),
    "cord_m": ("선 길이", "m", "high"),
    "price_krw": ("가격", "원", "low"),
}

COMPLAINTS = {
    "무거움": ["무겁", "무거", "무게", "팔 아", "팔이 아"],  # 무거워요: ㅂ-irregular stem
    "소음": ["시끄", "소음", "소리가 커", "소리가 크"],
    "뜨거움": ["뜨거", "과열", "화상"],
    "고장": ["고장", "망가", "불량", "안 켜", "꺼져", "꺼짐"],
    "AS 불편": ["AS", "A/S", "에이에스", "서비스센터", "수리"],
    "돼지코·플러그": ["돼지코", "변환", "어댑터", "플러그"],
    "선 짧음": ["선이 짧", "선 짧", "코드가 짧", "줄이 짧"],
    "부피·보관": ["부피", "크다", "커요", "안 접", "접이"],
    "냄새": ["냄새", "탄내"],
}
PRAISE = {
    "바람 셈": ["바람이 세", "바람 세", "풍량", "빨리 마", "금방 마", "빨리 말"],
    "가벼움": ["가볍", "가벼"],
    "디자인": ["예쁘", "예뻐", "이뻐", "디자인"],
    "가성비": ["가성비", "가격 대비", "저렴"],
    "조용함": ["조용"],
    "머릿결": ["윤기", "부스스", "찰랑", "머릿결"],
}


def split_reviews(text: str) -> List[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def theme_counts(reviews: List[str], lexicon: Dict[str, List[str]]) -> Dict[str, int]:
    """How many reviews mention each theme at least once."""
    return {theme: sum(any(k.lower() in r.lower() for k in keys) for r in reviews) for theme, keys in lexicon.items()}


def ingest(project: Path, research: Dict[str, Any]) -> Dict[str, Any]:
    """Fold counts from inputs/<KEY>_reviews.txt into the product's praise/complaints."""
    for p in research["products"]:
        f = project / "inputs" / f"{p['key']}_reviews.txt"
        if not f.exists():
            continue
        reviews = split_reviews(f.read_text(encoding="utf-8"))
        p["review_sample"] = {"count": len(reviews), "src": str(f.relative_to(project))}
        for field, lexicon in (("complaints", COMPLAINTS), ("praise", PRAISE)):
            counts = theme_counts(reviews, lexicon)
            known = {t["chip"]: t for t in p.get(field, [])}
            for chip, n in counts.items():
                if n:
                    t = known.setdefault(chip, {"chip": chip, "say": chip, "urls": []})
                    t.update(sources=n, basis=f"리뷰 {len(reviews)}건 중 {n}건")
            p[field] = sorted(known.values(), key=lambda t: -t.get("sources", 0))
    return research


def validate(r: Dict[str, Any]) -> List[str]:
    """Problems that would put an unsourced claim on screen."""
    bad = []
    if len(r.get("products", [])) != 2:
        bad.append("products: exactly two products are compared")
    if not isinstance(r.get("sources_read"), int) or r["sources_read"] < 1:
        bad.append("sources_read: the real number of review pages read (shown on screen)")
    for p in r.get("products", []):
        for k in ("key", "short", "name"):
            if not p.get(k):
                bad.append(f"{p.get('key', '?')}.{k} missing")
        for key, spec in p.get("specs", {}).items():
            if spec.get("value") is not None and not spec.get("src"):
                bad.append(f"{p['key']}.specs.{key}: value without src")
        for field in ("complaints", "praise"):
            for t in p.get(field, []):
                if not (t.get("urls") or t.get("basis")):
                    bad.append(f"{p['key']}.{field}.{t.get('chip')}: no source")
        if not p.get("complaints"):
            bad.append(f"{p['key']}.complaints: the short needs at least one real complaint per product")
    keys = {p.get("key") for p in r.get("products", [])}
    for row in r.get("checklist", []):
        if row.get("winner") not in keys | {"tie"}:
            bad.append(f"checklist.{row.get('label')}: winner must be a product key or 'tie'")
        if not row.get("basis"):
            bad.append(f"checklist.{row.get('label')}: basis (spec key or source) missing")
    if not r.get("disclosure", {}).get("video"):
        bad.append("disclosure.video: the on-screen affiliate disclosure is required")
    return bad
