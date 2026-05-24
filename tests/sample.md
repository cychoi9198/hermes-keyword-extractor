---
title: HermesAgent 키워드 추출
tags: [search, markdown]
---

# HermesAgent 키워드 추출 시스템

LLM 없이 Markdown 문서에서 검색 최적화 키워드를 생성하는 시스템이다.
오프라인에서 빠르게 동작하며 Markdown 구조를 적극 활용한다.

## 핵심 추출 모듈

여러 알고리즘을 병렬로 돌려 결과를 앙상블로 혼합한다.

- **Markdown 구조 추출**은 제목과 굵은 글씨에 가중치를 준다.
- **YAKE 추출**은 코퍼스 없이 단일 문서에서 통계 기반 키워드를 뽑는다.
- **TextRank 추출**은 단어 동시출현 그래프와 PageRank를 사용한다.
- **RAKE 추출**은 명사구 기반으로 긴 키워드를 잘 뽑는다.

## 기술 스택

Markdig, networkx, SQLite 같은 도구를 사용할 수 있고,
한국어 처리는 Mecab-ko 대신 kiwipiepy 를 권장한다.

```python
# 이 코드 블록은 전처리에서 제거되어야 한다.
print("hello keyword")
```

자세한 내용은 https://example.com/hermes 문서를 참고하라.
