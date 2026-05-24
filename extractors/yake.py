"""YAKE 추출기 (단일 문서 통계 기반, 코퍼스 불필요).

TF-IDF의 IDF 코퍼스 문제를 피하기 위해 채택. casing/position/frequency/
relatedness/sentence-spread 5개 특징으로 단어 점수 S(w)를 구하고(낮을수록 중요),
n-gram 후보 점수로 확장한 뒤 1/(1+S)로 뒤집어 "높을수록 중요"로 반환한다.
Campos et al., 2020 의 YAKE 공식을 경량 구현.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from statistics import mean, pstdev
from typing import Dict, List

from common import Doc


def _term_scores(sent_terms: List[List[str]]):
    tf = Counter()
    tf_cap = Counter()
    tf_acro = Counter()
    sent_of = defaultdict(set)
    positions = defaultdict(list)
    left_distinct = defaultdict(set)
    right_distinct = defaultdict(set)
    left_total = Counter()
    right_total = Counter()
    surface_of = defaultdict(Counter)

    for si, terms in enumerate(sent_terms):
        for i, surf in enumerate(terms):
            t = surf.lower()
            tf[t] += 1
            surface_of[t][surf] += 1
            sent_of[t].add(si)
            positions[t].append(si)
            if surf.isupper() and surf.isalpha() and len(surf) > 1:
                tf_acro[t] += 1
            elif surf[0].isupper():
                tf_cap[t] += 1
            if i > 0:
                left_distinct[t].add(terms[i - 1].lower())
                left_total[t] += 1
            if i < len(terms) - 1:
                right_distinct[t].add(terms[i + 1].lower())
                right_total[t] += 1

    if not tf:
        return {}, {}, surface_of

    max_tf = max(tf.values())
    counts = list(tf.values())
    denom = mean(counts) + pstdev(counts)
    n_sent = max(1, len(sent_terms))

    S: Dict[str, float] = {}
    for t, freq in tf.items():
        casing = max(tf_cap[t], tf_acro[t]) / (1.0 + math.log(freq + 1))
        median_pos = sorted(positions[t])[len(positions[t]) // 2]
        position = math.log(math.log(3 + median_pos) + math.e)
        tf_norm = freq / denom if denom else freq
        wl = (len(left_distinct[t]) / left_total[t]) if left_total[t] else 0.0
        wr = (len(right_distinct[t]) / right_total[t]) if right_total[t] else 0.0
        relatedness = 1.0 + (wl + wr) * (freq / max_tf)
        different = len(sent_of[t]) / n_sent
        S[t] = (relatedness * position) / (
            casing + (tf_norm / relatedness) + (different / relatedness)
        )
    return S, tf, surface_of


def extract(doc: Doc, tok, config: dict) -> Dict[str, float]:
    sent_terms = tok.content_per_sentence(doc.text)
    S, _tf, surface_of = _term_scores(sent_terms)
    if not S:
        return {}

    max_n = min(3, config["ngram_range"][1])
    cand_count = Counter()
    cand_terms: Dict[tuple, tuple] = {}
    for terms in sent_terms:
        low = [t.lower() for t in terms]
        for n in range(1, max_n + 1):
            for i in range(len(low) - n + 1):
                key = tuple(low[i : i + n])
                if all(k in S for k in key):
                    cand_count[key] += 1
                    cand_terms[key] = key

    out: Dict[str, float] = {}
    for key, tf_kw in cand_count.items():
        prod_s = 1.0
        sum_s = 0.0
        for k in key:
            prod_s *= S[k]
            sum_s += S[k]
        s_kw = prod_s / (tf_kw * (1.0 + sum_s))
        importance = 1.0 / (1.0 + s_kw)
        surface = " ".join(surface_of[k].most_common(1)[0][0] for k in key)
        out[surface] = max(out.get(surface, 0.0), importance)
    return out
