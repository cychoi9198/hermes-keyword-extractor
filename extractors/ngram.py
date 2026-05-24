"""N-Gram 추출기.

문장별 콘텐츠 단어에서 uni/bi/tri-gram을 생성하고 빈도 기반으로 점수화한다.
검색 친화적인 단어 조합(Bigram/Trigram)을 보강하는 역할.
"""
from __future__ import annotations

from collections import Counter
from typing import Dict

from common import Doc


def extract(doc: Doc, tok, config: dict) -> Dict[str, float]:
    lo, hi = config["ngram_range"]
    counts = Counter()
    for terms in tok.content_per_sentence(doc.text):
        for n in range(lo, hi + 1):
            for i in range(len(terms) - n + 1):
                gram = tuple(terms[i : i + n])
                counts[gram] += 1

    out: Dict[str, float] = {}
    for gram, c in counts.items():
        n = len(gram)
        if n >= 2 and c < 2:            # 반복되지 않는 멀티그램은 노이즈로 제외
            continue
        length_boost = 1.0 + 0.5 * (n - 1)
        out[" ".join(gram)] = c * length_boost
    return out
