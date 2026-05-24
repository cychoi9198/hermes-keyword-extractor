"""Entity 추출기 (고유명사/기술 용어 보존).

CamelCase, ALLCAPS, 하이픈 결합 기술어(TF-IDF, Mecab-ko), 사전 등재어를 식별한다.
앙상블 멤버가 아니라 부스트 신호로 쓰인다 (해당 키워드 점수에 가중).
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict

from common import Doc, words

_CAMEL_RE = re.compile(r"\b[A-Z][a-z]+(?:[A-Z][a-z0-9]+)+\b")        # HermesAgent
_ALLCAPS_RE = re.compile(r"\b[A-Z]{2,}\b")                            # JSON, RAG
_HYPHEN_RE = re.compile(r"\b[A-Za-z]+(?:-[A-Za-z]+)+\b")             # TF-IDF, Mecab-ko
_CAP_RE = re.compile(r"\b[A-Z][a-z]{2,}\b")                           # Markdown


def extract(doc: Doc, tok, config: dict) -> Dict[str, float]:
    text = doc.md
    counts = Counter()

    for rx in (_CAMEL_RE, _ALLCAPS_RE, _HYPHEN_RE, _CAP_RE):
        for m in rx.findall(text):
            counts[m] += 1

    # 사전 등재 기술어
    tech = config.get("tech_terms", [])
    if tech:
        low_text = text.lower()
        for term in tech:
            c = low_text.count(term.lower())
            if c:
                counts[term] = max(counts[term], c)

    # 한 글자/불용어 제거
    return {k: float(v) for k, v in counts.items() if len(k) >= 2}
