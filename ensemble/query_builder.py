"""Query Builder: 검색엔진 친화적 검색 문장 생성.

상위 키워드를 제목 중심으로 그룹핑해 몇 개의 검색 쿼리를 만든다.
중복은 토큰 단위로 제거해 "추출 시스템 추출" 같은 반복을 방지한다.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from common import norm_key


def _term_tokens(term: str, synonyms: Dict[str, str]) -> List[str]:
    return [k for k in (norm_key(w, synonyms) for w in term.split()) if k]


def build(
    ranked: List[str],
    title: Optional[str],
    config: dict,
    synonyms: Dict[str, str],
) -> List[str]:
    qcfg = config.get("queries", {})
    group = qcfg.get("group_size", 3)
    max_q = qcfg.get("max", 5)
    max_terms = group + 1
    if not ranked:
        return []

    queries: List[str] = []
    seen_sigs = set()

    def push(terms: List[str]):
        chosen: List[str] = []
        seen_tokens = set()
        for t in terms:
            if not t:
                continue
            toks = _term_tokens(t, synonyms)
            if not toks or all(x in seen_tokens for x in toks):
                continue           # 새 토큰이 없으면 통째로 건너뜀
            chosen.append(t)
            seen_tokens.update(toks)
            if len(chosen) >= max_terms:
                break
        if len(chosen) < 2:
            return
        sig = " ".join(sorted(seen_tokens))
        if sig not in seen_sigs:
            seen_sigs.add(sig)
            queries.append(" ".join(chosen))

    # 1) 제목 + 상위 키워드 (제목 토큰과 겹치지 않는 것 우선)
    if title:
        push([title] + ranked[: max_terms + 2])

    # 2) 상위 키워드 그룹 슬라이딩
    for i in range(0, min(len(ranked), max_q * group), group):
        push(ranked[i : i + group + 1])
        if len(queries) >= max_q:
            break

    return queries[:max_q]
