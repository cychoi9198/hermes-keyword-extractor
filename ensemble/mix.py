"""앙상블 혼합 엔진.

정규화된 모듈별 점수를 정규화 키 공간에서 가중 합산한다.
final = Σ weight_m · norm_score_m(key)
그 위에 Entity는 부스트 계수로 적용하고, Entity 전용어는 작은 floor로 보존한다.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, Tuple

from ensemble import dedup


def mix(
    member_norm: Dict[str, Dict[str, float]],
    weights: Dict[str, float],
    entity_norm: Dict[str, float],
    config: dict,
) -> Dict[str, Tuple[str, float]]:
    synonyms = config.get("synonyms", {})
    key_score: Dict[str, float] = defaultdict(float)
    surface_best: Dict[str, Tuple[float, str]] = {}

    def consider(key: str, surface: str, contrib: float):
        prev = surface_best.get(key)
        if prev is None or contrib > prev[0]:
            surface_best[key] = (contrib, surface)

    # 1) 멤버 가중 합산
    for module, scores in member_norm.items():
        w = weights.get(module, 0.0)
        if w <= 0:
            continue
        for key, (surface, score) in dedup.merge(scores, synonyms).items():
            contrib = w * score
            key_score[key] += contrib
            consider(key, surface, contrib)

    # 2) Entity 부스트 + 보존 floor
    boost = config.get("entity_boost", 1.0)
    floor = config.get("entity_floor", 0.05)
    entity_keys = set()
    if entity_norm:
        emax = max(entity_norm.values()) or 1.0
        for key, (surface, score) in dedup.merge(entity_norm, synonyms).items():
            entity_keys.add(key)
            if key not in key_score:                 # 멤버 미포착 고유명사 보존
                key_score[key] = floor * (score / emax)
                consider(key, surface, key_score[key])

    out: Dict[str, Tuple[str, float]] = {}
    for key, score in key_score.items():
        if key in entity_keys:
            score *= boost
        out[key] = (surface_best[key][1], score)
    return out
