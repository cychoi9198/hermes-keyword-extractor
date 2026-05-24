"""공용 타입, 기본 설정, 불용어, 정규화 헬퍼.

하드 의존성 없음(stdlib만 사용). config.yaml은 PyYAML이 설치돼 있을 때만
오버라이드로 로드되며, 없으면 아래 DEFAULT_CONFIG가 그대로 쓰인다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# --------------------------------------------------------------------------- #
# 기본 설정 (config.yaml 미존재 시 사용)
# --------------------------------------------------------------------------- #
DEFAULT_CONFIG: dict = {
    "top_k": 15,
    "ngram_range": [1, 3],
    "textrank": {"window": 4, "damping": 0.85, "iterations": 30},
    # 앙상블 멤버 가중치 (합 = 1.0). YAKE가 TF-IDF 자리를 대체.
    "weights": {
        "markdown": 0.30,
        "yake": 0.25,
        "textrank": 0.20,
        "rake": 0.15,
        "ngram": 0.10,
    },
    # Entity는 멤버가 아니라 부스트 계수로 적용된다.
    "entity_boost": 1.25,
    "markdown_weights": {
        "h1": 3.0, "h2": 2.0, "h3": 1.5, "h4": 1.3, "h5": 1.2, "h6": 1.1,
        "bold": 1.3, "bullet": 1.2, "first_paragraph": 1.5,
    },
    "queries": {"max": 5, "group_size": 3},
    # 알려진 기술 용어/고유명사 사전 (Entity 추출 보강)
    # body 전문(YAKE/RAKE/TextRank/N-gram)도 kiwi로 처리할지.
    # True: 한국어 품질 최상, 10KB~1-2초. False(기본): regex, 10KB~50ms 이내.
    "kiwi_full_text": False,
    # kiwi + regex 병행 모드: 두 토크나이저의 명사를 union하여 공급.
    # kiwi_full_text보다 recall↑, kiwi_full_text와 속도 유사.
    "kiwi_dual": False,
    "tech_terms": [
        "HermesAgent", "Markdown", "Markdig", "TextRank", "TF-IDF", "RAKE",
        "YAKE", "SQLite", "networkx", "scikit-learn", "FastText", "BM25",
        "RAG", "Mecab-ko", "kiwipiepy", "PageRank", "N-Gram", "JSON",
    ],
    # 교차 표기 병합용 소형 동의어 사전 (정규화 키 기준, 소문자)
    "synonyms": {
        "마크다운": "markdown",
        "텍스트랭크": "textrank",
        "헤르메스": "hermes",
        "키워드 추출": "키워드추출",
    },
}

# --------------------------------------------------------------------------- #
# 불용어
# --------------------------------------------------------------------------- #
STOPWORDS_EN = {
    "the", "a", "an", "and", "or", "but", "if", "then", "else", "of", "to",
    "in", "on", "at", "by", "for", "with", "as", "is", "are", "was", "were",
    "be", "been", "being", "this", "that", "these", "those", "it", "its",
    "from", "into", "than", "via", "not", "no", "can", "will", "may", "do",
}
STOPWORDS_KO = {
    "그리고", "그러나", "하지만", "또는", "또한", "즉", "및", "등", "수", "것",
    "들", "그", "이", "저", "더", "매우", "위해", "통해", "대한", "관한",
    "다음", "같은", "경우", "때문", "위한", "있는", "없는", "하는", "되는",
    "한다", "된다", "이다", "있다", "없다", "한", "각", "두", "여러",
    # 단독 조사·부사 (RAKE 구문 분리 + regex 폴백 필터용)
    "에서", "에게", "한테", "으로", "로서", "로써", "처럼", "보다", "까지",
    "부터", "마저", "조차", "이나", "라도", "든지", "에서는", "에게서",
}
STOPWORDS = STOPWORDS_EN | STOPWORDS_KO

# 한국어 조사/접미 (긴 것부터 제거; 1개만 떼어 명사 어간 근사)
_JOSA = sorted(
    [
        "으로부터", "로부터", "에서는", "에게서", "으로서", "으로써", "에서",
        "에게", "한테", "으로", "로서", "로써", "처럼", "보다", "까지", "부터",
        "마저", "조차", "이나", "이라도", "라도", "이든", "든지", "과의", "와의",
        "에는", "에도", "의", "을", "를", "이", "가", "은", "는", "에", "와",
        "과", "도", "만", "로", "랑", "님", "들",
    ],
    key=len,
    reverse=True,
)

_HANGUL_RE = re.compile(r"[가-힣]")
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-+.][A-Za-z0-9]+)*|[가-힣]+|\d+")


def is_hangul(token: str) -> bool:
    return bool(_HANGUL_RE.search(token))


def strip_josa(token: str) -> str:
    """한글 토큰에서 후행 조사 1개를 제거해 어간을 근사한다."""
    if not is_hangul(token):
        return token
    for j in _JOSA:
        if token.endswith(j) and len(token) - len(j) >= 1:
            stem = token[: -len(j)]
            if _HANGUL_RE.search(stem):
                return stem
    return token


def words(text: str) -> List[str]:
    """라틴/한글/숫자 런을 표면형 그대로 토큰화 (불용어 포함)."""
    return _WORD_RE.findall(text)


def is_stopword(token: str) -> bool:
    return token.lower() in STOPWORDS


def is_content(token: str) -> bool:
    """키워드 후보로 쓸 만한 토큰인지."""
    t = token.strip()
    if not t or t.isdigit():
        return False
    if is_stopword(t) or strip_josa(t).lower() in STOPWORDS:
        return False
    return len(t) >= 2


def norm_key(term: str, synonyms: Optional[Dict[str, str]] = None) -> str:
    """중복 병합용 정규화 키: 소문자 + 조사 제거 + 공백 정리 + 동의어 치환."""
    synonyms = synonyms or {}
    parts = [strip_josa(p).lower() for p in words(term)]
    parts = [synonyms.get(p, p) for p in parts]
    key = " ".join(p for p in parts if p)
    return synonyms.get(key, key)


@dataclass
class Doc:
    """전처리 결과 컨테이너."""
    raw: str
    text: str                       # 마크업 제거된 평문 (통계 모듈용)
    md: str                         # 코드 제거 + 마크업 보존 (구조/엔티티용)
    title: Optional[str] = None
    headings: List = field(default_factory=list)      # (level:int, text:str)
    bold: List[str] = field(default_factory=list)
    bullets: List[str] = field(default_factory=list)
    first_paragraph: str = ""
