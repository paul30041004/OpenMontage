"""research.json -> script.json: the five beats of the review-curator format.

hook (0-5s)    the buyer's dilemma and the real number of sources read; no product verdict yet
spec (5-18s)   exactly one number compared, the one a buyer feels most
cons (18-35s)  each product's most-cited complaints (the trust beat)
check (35-48s) a short checklist of who wins what
verdict (48s-) "A if you want X, B if you want Y", then the pinned-comment CTA

Each beat keeps the display text (captions, screen) and the spoken text (brand names
spelled out, numbers in Hangul so TTS does not misread them) as aligned parts, so a
caption chunk or a cue in the display text can be timed against the narration audio.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from .research import SPECS

# how strongly a buyer feels a difference in each spec; the biggest weighted gap is the one compared
FELT = {"weight_g": 1.2, "wind_mps": 1.2, "rpm": 0.6, "cord_m": 0.8}
UNIT_SAY = {"g": "그램", "m/s": "미터", "rpm": "알피엠", "m": "미터", "W": "와트", "원": "원"}
MORE = {"weight_g": "가볍습니다", "wind_mps": "셉니다", "rpm": "빠릅니다", "cord_m": "넉넉합니다"}  # 깁니다 is misread by VoxCPM
BADGE = {"weight_g": "더 가벼움", "wind_mps": "더 강함", "rpm": "더 빠름", "cord_m": "더 김"}
NATIVE = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉", "열"]

DIGITS = "영일이삼사오육칠팔구"


def num_ko(x: float) -> str:
    """Sino-Korean reading: 430 -> 사백삼십, 2.5 -> 이 점 오, 110000 -> 십일만."""
    if x != int(x):
        whole, frac = f"{x}".split(".")
        return f"{num_ko(int(whole))} 점 {''.join(DIGITS[int(d)] for d in frac)}"
    n = int(x)
    if n == 0:
        return "영"
    out = ""
    for unit, size in (("억", 10 ** 8), ("만", 10 ** 4), ("", 1)):
        chunk, n = divmod(n, size)
        if not chunk:
            continue
        s = ""
        for u, d in (("천", 1000), ("백", 100), ("십", 10), ("", 1)):
            k, chunk = divmod(chunk, d)
            if k:
                s += ("" if k == 1 and u else DIGITS[k]) + u
        out += s + unit
    return out


def num_disp(x: float) -> str:
    if x >= 10000 and x % 1000 == 0:
        return f"{x / 10000:g}만"
    return f"{x:,.0f}" if x == int(x) else f"{x:g}"


def batchim(word: str) -> bool:
    ch = word.rstrip(" .,!?")[-1:]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    return ch in "013678LMNRlmnr"  # 영 일 삼 육 칠 팔, and letters read with a final consonant


def josa(word: str, pair: str) -> str:
    """josa("샤오미", "이/가") -> "가"; decided on the spoken form of the word."""
    with_b, without_b = pair.split("/")
    return with_b if batchim(word) else without_b


class Line:
    """Display and spoken text built in aligned parts."""

    def __init__(self) -> None:
        self.parts: List[Tuple[str, str]] = []

    def add(self, disp: str, spoken: Optional[str] = None) -> "Line":
        self.parts.append((disp, disp if spoken is None else spoken))
        return self

    @property
    def disp(self) -> str:
        return "".join(d for d, _ in self.parts)

    @property
    def spoken(self) -> str:
        return "".join(s for _, s in self.parts)

    def to_spoken(self, offset: int) -> int:
        """Map a display-text offset to the spoken-text offset (linear inside a part)."""
        d0 = s0 = 0
        for d, s in self.parts:
            if offset <= d0 + len(d):
                return s0 + round((offset - d0) * len(s) / max(1, len(d)))
            d0, s0 = d0 + len(d), s0 + len(s)
        return s0


def chunks(text: str, width: int = 15) -> List[Tuple[int, int]]:
    """Caption chunks as display offsets: break after sentence marks and commas, then at spaces."""
    out = []
    for m in re.finditer(r"(?:[^.,!?]|(?<=\d)[.,](?=\d))+[.,!?]?\s*", text):  # 1.7m is not a sentence end
        seg_start, seg = m.start(), m.group()
        while len(seg.strip()) > width:
            cut = seg.rfind(" ", 0, width + 1)
            cut = cut if cut > 0 else width
            out.append((seg_start, seg_start + cut))
            seg_start, seg = seg_start + cut + 1, seg[cut + 1:]
        if seg.strip():
            out.append((seg_start, seg_start + len(seg.rstrip())))
    return [(a, b) for a, b in out if text[a:b].strip()] or [(0, len(text))]


def _spec_focus(r: Dict[str, Any]) -> Optional[str]:
    if r.get("spec_focus"):
        return r["spec_focus"]
    a, b = r["products"]
    best, score = None, 0.0
    for key, w in FELT.items():
        va, vb = (p.get("specs", {}).get(key, {}) for p in (a, b))
        if va.get("value") and vb.get("value") and va.get("src") and vb.get("src"):
            s = w * abs(va["value"] - vb["value"]) / max(va["value"], vb["value"])
            if s > score:
                best, score = key, s
    return best


def build(r: Dict[str, Any]) -> Dict[str, Any]:
    A, B = r["products"]
    sa, sb = A.get("tts_short") or A["short"], B.get("tts_short") or B["short"]
    beats = []

    def beat(bid: str, line: Line, screen: Dict[str, Any], cues: Dict[str, str]) -> None:
        text = line.disp
        beats.append({
            "id": bid, "narration": text, "tts": line.spoken, "screen": screen,
            # cue name -> spoken offset where it fires (first occurrence of the phrase in the display text)
            "cues": {k: line.to_spoken(text.find(p)) for k, p in cues.items() if p and text.find(p) >= 0},
            "captions": [{"text": text[a:b].strip(), "s0": line.to_spoken(a), "s1": line.to_spoken(b)} for a, b in chunks(text)],
        })

    # hook
    n, unit = r["sources_read"], r.get("basis_unit", "건")
    n_say = NATIVE[n] if unit in ("곳", "개") and n <= 10 else num_ko(n)
    L = Line().add(f"{r['category']} ")
    if r.get("budget_label"):  # "6~7만 원대" is read as "육칠만 원대" via budget_say
        L.add(f"{r['budget_label']} ", f"{r.get('budget_say') or r['budget_label']} ")
    L.add("살 때, ")
    L.add(A["short"], sa).add(f"{josa(sa, '이랑/랑')} ").add(B["short"], sb)
    L.add(" 중에 고민되시죠? ").add(f"{r.get('basis_label', '공개 리뷰')} ").add(f"{n}{unit}", f"{n_say} {unit}")
    L.add(f"{josa(unit, '을/를')} 정리해 드립니다.")
    beat("hook", L, {"headline": r.get("hook_headline") or f"{r['category']} {r.get('budget_label', '')}\n사기 전에 이것만 보세요",
                     "badge": f"{r.get('basis_label', '공개 리뷰')} {n}{unit} 정리"},
         {"a": A["short"], "b": B["short"], "badge": f"{n}{unit}"})

    # spec: one number
    key = _spec_focus(r)
    if key:
        label, unit, better = SPECS[key]
        va, vb = A["specs"][key]["value"], B["specs"][key]["value"]
        win, lose = (A, B) if (va < vb) == (better == "low") else (B, A)
        sw = win.get("tts_short") or win["short"]
        diff = round(abs(va - vb), 1)
        us = UNIT_SAY.get(unit, unit)
        L = Line().add(f"첫 번째, {label}입니다. ")
        L.add(A["short"], sa).add(f"{josa(sa, '은/는')} ").add(f"{num_disp(va)}{unit}", f"{num_ko(va)} {us}").add(", ")
        L.add(B["short"], sb).add(f"{josa(sb, '은/는')} ").add(f"{num_disp(vb)}{unit}", f"{num_ko(vb)} {us}").add(". ")
        L.add(win["short"], sw).add(f"{josa(sw, '이/가')} ").add(f"{num_disp(diff)}{unit}", f"{num_ko(diff)} {us}").add(f" 더 {MORE[key]}.")
        beat("spec", L, {"label": label, "unit": unit, "a": va, "b": vb, "better": better, "winner": win["key"], "badge": BADGE[key],
                         "src": [A["specs"][key]["src"], B["specs"][key]["src"]], "note": r.get("spec_note", "")},
             {"a": A["short"], "b": B["short"], "winner": f"{num_disp(diff)}{unit}"})

    # cons: the two most-cited complaints each
    def top(p: Dict[str, Any]) -> List[Dict[str, Any]]:
        return sorted(p["complaints"], key=lambda t: -t.get("sources", 0))[:2]

    def said(ts: List[Dict[str, Any]]) -> str:
        names = [t.get("say") or t["chip"] for t in ts]
        return names[0] if len(names) == 1 else f"{names[0]}{josa(names[0], '과/와')} {names[1]}"

    ca, cb = top(A), top(B)
    xa, xb = said(ca), said(cb)
    # worded as "reviews mention", not "most complained": counts are often small
    L = Line().add("두 번째, 진짜 중요한 단점입니다. ")
    L.add(A["short"], sa).add(f"{josa(sa, '은/는')} {xa}{josa(xa, '을/를')} 아쉬워하는 후기가 있고, ")
    L.add(B["short"], sb).add(f"{josa(sb, '은/는')} {xb}{josa(xb, '이/가')} 단점으로 꼽혔습니다.")

    def chip(t: Dict[str, Any]) -> Dict[str, Any]:
        return {"chip": t["chip"], "count": t.get("basis") or f"{t.get('sources', 0)}곳 언급"}

    beat("cons", L, {"a": [chip(t) for t in ca], "b": [chip(t) for t in cb]}, {"a": A["short"], "b": B["short"]})

    # check
    rows = r.get("checklist", [])[:3]
    if rows:
        L = Line().add("세 번째, 편의성입니다. ")
        cues = {}
        for i, row in enumerate(rows):
            say = row.get("say") or row["label"]
            cues[f"row{i}"] = say
            last = i == len(rows) - 1
            if row["winner"] == "tie":
                L.add(f"{say}{josa(say, '은/는')} " + ("비슷합니다." if last else "비슷하고, "))
                continue
            w = A if row["winner"] == A["key"] else B
            sw = w.get("tts_short") or w["short"]
            L.add(f"{say}{josa(say, '은/는')} ").add(w["short"], sw).add("." if last else ", ")
        beat("check", L, {"rows": [{"label": row["label"], "winner": row["winner"], "basis": row.get("basis_label", "")} for row in rows]}, cues)

    # verdict + CTA
    fa, fb = r["for_whom"][A["key"]], r["for_whom"][B["key"]]
    # with "결론" as the first word VoxCPM clips it to 실론/질론
    L = Line().add("마지막으로, 결론입니다. ").add(f"{fa}{josa(fa, '이라면/라면')} ").add(A["short"], sa).add(", ")
    L.add(f"{fb}{josa(fb, '이라면/라면')} ").add(B["short"], sb).add(f"{josa(sb, '을/를')} 고르세요. ")
    L.add("최저가 링크는 고정 댓글에 남겨둘게요.")
    beat("verdict", L, {"a": fa, "b": fb, "cta": "최저가 링크는 고정 댓글에"}, {"a": fa, "b": fb, "cta": "최저가"})

    return {"version": "1.0", "format": "review-curator-60", "products": [
        {k: p.get(k) for k in ("key", "short", "name", "model", "price_krw")} for p in (A, B)],
        "disclosure": r["disclosure"], "beats": beats}
