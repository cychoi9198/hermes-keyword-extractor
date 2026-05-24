"""TextRank 추출기 (키워드용 단어 동시출현 그래프 + 가중 PageRank).

문장 요약용 cosine 그래프가 아니라 Mihalcea & Tarau(2004)의 키워드 추출 방식:
슬라이딩 윈도 내 단어 공동출현으로 무방향 가중 그래프를 만들고 PageRank로
중요도를 구한 뒤, 인접 상위 단어를 병합해 키워드 구를 생성한다.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from common import Doc


def _pagerank(nodes, edges, damping: float, iters: int) -> Dict[str, float]:
    if not nodes:
        return {}
    out_w = defaultdict(float)
    for (a, b), w in edges.items():
        out_w[a] += w
        out_w[b] += w
    adj = defaultdict(list)
    for (a, b), w in edges.items():
        adj[a].append((b, w))
        adj[b].append((a, w))

    n = len(nodes)
    score = {v: 1.0 / n for v in nodes}
    for _ in range(iters):
        nxt = {}
        for v in nodes:
            s = (1.0 - damping) / n
            for (u, w) in adj[v]:
                if out_w[u] > 0:
                    s += damping * (w / out_w[u]) * score[u]
            nxt[v] = s
        score = nxt
    return score


def extract(doc: Doc, tok, config: dict) -> Dict[str, float]:
    cfg = config["textrank"]
    window = cfg["window"]

    sent_terms = tok.content_per_sentence(doc.text)
    nodes = set()
    edges: Dict[tuple, float] = defaultdict(float)
    for terms in sent_terms:
        low = [t.lower() for t in terms]
        nodes.update(low)
        for i in range(len(low)):
            for j in range(i + 1, min(i + window, len(low))):
                if low[i] == low[j]:
                    continue
                key = tuple(sorted((low[i], low[j])))
                edges[key] += 1.0
    if not nodes:
        return {}

    rank = _pagerank(nodes, edges, cfg["damping"], cfg["iterations"])

    # 표면형 매핑 (가장 흔한 표기)
    from collections import Counter
    surf = defaultdict(Counter)
    for terms in sent_terms:
        for t in terms:
            surf[t.lower()][t] += 1

    out: Dict[str, float] = {}
    for w, r in rank.items():
        s = surf[w].most_common(1)[0][0] if surf[w] else w
        out[s] = r

    # 인접 상위 단어 병합 → 키워드 구
    top = set(sorted(rank, key=rank.get, reverse=True)[: max(5, len(rank) // 3)])
    for terms in sent_terms:
        low = [t.lower() for t in terms]
        i = 0
        while i < len(low):
            if low[i] in top:
                j = i
                while j + 1 < len(low) and low[j + 1] in top:
                    j += 1
                if j > i:
                    span = terms[i : j + 1]
                    surface = " ".join(span)
                    score = sum(rank[t.lower()] for t in span)
                    out[surface] = max(out.get(surface, 0.0), score)
                i = j + 1
            else:
                i += 1
    return out
