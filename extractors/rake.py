"""RAKE 추출기 (Rapid Automatic Keyword Extraction).

불용어/구두점으로 분리된 후보 구(phrase)를 만들고, 단어 점수 = 출현구 길이합/빈도
(degree/frequency)로 계산한 뒤 구 점수를 합산한다. 긴 명사구 추출에 강하다.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from common import Doc


def extract(doc: Doc, tok, config: dict) -> Dict[str, float]:
    # 문장별 콘텐츠 단어 = 불용어 제거된 토큰 → 인접한 것들을 후보 구로 본다.
    phrases: List[List[str]] = []
    for terms in tok.content_per_sentence(doc.text):
        if terms:
            phrases.append(terms)
    if not phrases:
        return {}

    freq = defaultdict(int)
    degree = defaultdict(int)
    for phrase in phrases:
        plen = len(phrase)
        for w in phrase:
            wl = w.lower()
            freq[wl] += 1
            degree[wl] += plen          # 자기 자신 포함 (표준 RAKE)

    word_score = {w: degree[w] / freq[w] for w in freq}

    out: Dict[str, float] = {}
    for phrase in phrases:
        if len(phrase) > 4:             # 너무 긴 구는 검색 키워드로 부적합
            continue
        surface = " ".join(phrase)
        score = sum(word_score[w.lower()] for w in phrase)
        out[surface] = max(out.get(surface, 0.0), score)
    return out
