"""점수 정규화: 모듈별 점수 범위를 [0,1]로 통일.

normalized = score / module_max_score  (제안서 공식)
"""
from __future__ import annotations

from typing import Dict


def normalize(scores: Dict[str, float]) -> Dict[str, float]:
    if not scores:
        return {}
    m = max(scores.values())
    if m <= 0:
        return {k: 0.0 for k in scores}
    return {k: v / m for k, v in scores.items()}
