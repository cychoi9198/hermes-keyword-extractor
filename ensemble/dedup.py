"""중복 제거 / 유사 키워드 병합.

정규화 키(소문자 + 조사 제거 + 동의어 치환)로 그룹핑해, 표면형이 달라도
같은 의미면 하나로 합친다. 교차 표기 병합("마크다운"↔"markdown")은 소형
동의어 사전으로 처리하며, 그 외는 동일 스크립트 정규화에 의존한다.
"""
from __future__ import annotations

from typing import Dict, Tuple

from common import norm_key


def merge(scores: Dict[str, float], synonyms: Dict[str, str]) -> Dict[str, Tuple[str, float]]:
    """surface->score 를 norm_key->(best_surface, score)로 병합."""
    groups: Dict[str, Dict] = {}
    for surface, score in scores.items():
        key = norm_key(surface, synonyms)
        if not key:
            continue
        g = groups.setdefault(key, {"score": 0.0, "best": surface, "best_score": -1.0})
        g["score"] = max(g["score"], score)        # 모듈 간 동일 키는 최댓값 채택
        # 대표 표면형: 개별 점수가 가장 높은 것, 동점이면 더 긴 표기
        if score > g["best_score"] or (
            score == g["best_score"] and len(surface) > len(g["best"])
        ):
            g["best_score"] = score
            g["best"] = surface
    return {k: (g["best"], g["score"]) for k, g in groups.items()}
