"""Markdown 구조 기반 추출기.

제목/굵은 글씨/리스트/첫 문단의 위치 가중치를 반영해 후보 명사 점수를 누적한다.
"""
from __future__ import annotations

from typing import Dict

from common import Doc


def extract(doc: Doc, tok, config: dict) -> Dict[str, float]:
    w = config["markdown_weights"]
    scores: Dict[str, float] = {}

    def add(text: str, weight: float):
        for term in tok.nouns(text):
            scores[term] = scores.get(term, 0.0) + weight

    for level, text in doc.headings:
        add(text, w.get(f"h{level}", 1.0))
    for b in doc.bold:
        add(b, w["bold"])
    for b in doc.bullets:
        add(b, w["bullet"])
    if doc.first_paragraph:
        add(doc.first_paragraph, w["first_paragraph"])

    return scores
