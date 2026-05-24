"""플러그형 토크나이저.

설치돼 있으면 kiwipiepy(형태소 분석)를 쓰고, 없으면 정규식 폴백으로 degrade.

성능 전략 (두 가지 병목 해소):
  1. Kiwi 싱글턴: Kiwi() 초기화(~700ms)를 프로세스당 1회만 지불.
  2. 세 가지 body 처리 모드:
     - kiwi_full_text=False (기본, 하이브리드):
         nouns()             → kiwi (짧은 구조 텍스트 — 제목/굵은글씨/리스트)
         content_per_sentence() → regex (10KB ~14ms)
     - kiwi_full_text=True (고품질):
         nouns()             → kiwi
         content_per_sentence() → kiwi (10KB ~90ms)
     - kiwi_dual=True (최고 recall):
         nouns()             → kiwi
         content_per_sentence() → kiwi ∪ regex union per sentence
         kiwi_full_text보다 precision↑recall↑, 속도는 kiwi_full_text와 유사.
"""
from __future__ import annotations

import re
from typing import Dict, List

from common import is_content, is_stopword, strip_josa, words

_SENT_SPLIT_RE = re.compile(r"(?<=[\.!?。！?])\s+|\n+")
_KIWI_NOUN_TAGS = {"NNG", "NNP", "NP", "SL", "SH", "SN"}
_VERBAL_ENDINGS = ("다",)

# ── Kiwi 싱글턴 ──────────────────────────────────────────────────────────────
# 프로세스당 한 번만 초기화한다. 여러 문서/추출기가 같은 인스턴스를 공유.
_KIWI_INSTANCE = None
_KIWI_LOAD_ATTEMPTED = False


def _get_kiwi():
    global _KIWI_INSTANCE, _KIWI_LOAD_ATTEMPTED
    if _KIWI_LOAD_ATTEMPTED:
        return _KIWI_INSTANCE
    _KIWI_LOAD_ATTEMPTED = True
    try:
        from kiwipiepy import Kiwi  # type: ignore
        _KIWI_INSTANCE = Kiwi()
    except Exception:
        _KIWI_INSTANCE = None
    return _KIWI_INSTANCE


def _looks_verbal(stem: str) -> bool:
    from common import is_hangul
    return is_hangul(stem) and stem.endswith(_VERBAL_ENDINGS)


def _regex_nouns(text: str) -> List[str]:
    out = []
    for w in words(text):
        if not is_content(w):
            continue
        stem = strip_josa(w)
        if len(stem) >= 2 and not is_stopword(stem) and not _looks_verbal(stem):
            out.append(stem)
    return out


def _regex_sentences(text: str) -> List[str]:
    return [s for s in (p.strip() for p in _SENT_SPLIT_RE.split(text)) if s]


# ── Tokenizer 클래스 ──────────────────────────────────────────────────────────

class Tokenizer:
    """문장/단어/명사 추출 공통 인터페이스.

    kiwi는 짧은 구조 텍스트(nouns)에만 쓰고, body 전문(content_per_sentence)은
    기본적으로 regex를 써서 속도 목표(50ms/10KB)를 달성한다.
    config에서 kiwi_full_text: true 로 전환하면 body도 kiwi 사용(고품질, 느림).
    """

    def __init__(
        self,
        use_kiwi: bool = True,
        full_text_kiwi: bool = False,
        dual_kiwi: bool = False,
    ):
        self.kiwi = _get_kiwi() if use_kiwi else None
        self.backend = "kiwi" if self.kiwi else "regex"
        # dual_kiwi가 True면 full_text_kiwi는 무시 (dual이 상위)
        self.dual_kiwi = dual_kiwi and (self.kiwi is not None)
        self.full_text_kiwi = (not self.dual_kiwi) and full_text_kiwi and (self.kiwi is not None)

        # 인스턴스 캐시 (동일 텍스트 중복 처리 방지)
        self._cache_nouns: Dict[int, List[str]] = {}
        self._cache_sents: Dict[int, List[str]] = {}
        self._cache_cps: Dict[int, List[List[str]]] = {}

    def _key(self, text: str) -> int:
        return hash(text)

    # ── 문장 분리 ─────────────────────────────────────────────────────────────

    def sentences(self, text: str) -> List[str]:
        k = self._key(text)
        if k not in self._cache_sents:
            if (self.full_text_kiwi or self.dual_kiwi) and self.kiwi:
                try:
                    self._cache_sents[k] = [
                        s.text for s in self.kiwi.split_into_sents(text) if s.text.strip()
                    ]
                    return self._cache_sents[k]
                except Exception:
                    pass
            self._cache_sents[k] = _regex_sentences(text)
        return self._cache_sents[k]

    # ── 표면 단어 ─────────────────────────────────────────────────────────────

    def words(self, text: str) -> List[str]:
        return words(text)

    # ── 명사형 콘텐츠 단어 (kiwi 사용 — 짧은 구조 텍스트 전용) ─────────────

    def nouns(self, text: str) -> List[str]:
        """Markdown 구조 요소(제목/굵은글씨/리스트) 전용.
        짧은 문자열이므로 kiwi를 써도 빠르고, 캐시로 반복 호출을 차단한다.
        """
        k = self._key(text)
        if k not in self._cache_nouns:
            if self.kiwi:
                try:
                    out: List[str] = []
                    for tok in self.kiwi.tokenize(text):
                        if (tok.tag in _KIWI_NOUN_TAGS
                                and len(tok.form) >= 2
                                and not is_stopword(tok.form)):
                            out.append(tok.form)
                    self._cache_nouns[k] = out
                    return out
                except Exception:
                    pass
            self._cache_nouns[k] = _regex_nouns(text)
        return self._cache_nouns[k]

    # ── 문장별 콘텐츠 단어 (body 전문용 — 기본 regex, 옵션으로 kiwi) ─────────

    def content_per_sentence(self, text: str) -> List[List[str]]:
        """YAKE/RAKE/TextRank/N-Gram 이 부르는 full-text 처리 경로.

        kiwi_dual=True     : kiwi ∪ regex union per sentence (최고 recall)
        kiwi_full_text=True: kiwi only (고품질 한국어)
        기본(둘 다 False)   : regex (10KB 기준 ~14ms)
        """
        k = self._key(text)
        if k not in self._cache_cps:
            if self.dual_kiwi:
                self._cache_cps[k] = self._cps_dual(text)
            elif self.full_text_kiwi and self.kiwi:
                self._cache_cps[k] = self._cps_kiwi(text)
            else:
                self._cache_cps[k] = [
                    _regex_nouns(s) for s in _regex_sentences(text)
                ]
        return self._cache_cps[k]

    def _kiwi_sents_and_tokens(self, text: str):
        """kiwi split_into_sents + tokenize 결과를 (sents_obj, all_toks) 로 반환."""
        sents_obj = [s for s in self.kiwi.split_into_sents(text) if s.text.strip()]
        all_toks = list(self.kiwi.tokenize(text))
        return sents_obj, all_toks

    def _cps_kiwi(self, text: str) -> List[List[str]]:
        """kiwi full-text 경로: tokenize 1회 → 문장 경계로 분할."""
        try:
            sents_obj, all_toks = self._kiwi_sents_and_tokens(text)
            sent_starts = [s.start for s in sents_obj]
            result: List[List[str]] = [[] for _ in sents_obj]
            for tok in all_toks:
                if (tok.tag not in _KIWI_NOUN_TAGS
                        or len(tok.form) < 2
                        or is_stopword(tok.form)):
                    continue
                lo, hi, si = 0, len(sent_starts) - 1, 0
                while lo <= hi:
                    mid = (lo + hi) // 2
                    if sent_starts[mid] <= tok.start:
                        si = mid; lo = mid + 1
                    else:
                        hi = mid - 1
                result[si].append(tok.form)
            return result or [[]]
        except Exception:
            return [_regex_nouns(s) for s in _regex_sentences(text)]

    def _cps_dual(self, text: str) -> List[List[str]]:
        """kiwi ∪ regex 병행 경로.

        - 문장 경계: kiwi.split_into_sents (더 정확)
        - 각 문장 토큰: kiwi 명사 + regex 명사 합집합
          kiwi가 잡는 한국어 형태소와 regex가 잡는 영어/기술어를 모두 확보.
        """
        try:
            sents_obj, all_toks = self._kiwi_sents_and_tokens(text)
            sent_starts = [s.start for s in sents_obj]

            # kiwi 명사를 문장별로 배분
            kiwi_result: List[List[str]] = [[] for _ in sents_obj]
            for tok in all_toks:
                if (tok.tag not in _KIWI_NOUN_TAGS
                        or len(tok.form) < 2
                        or is_stopword(tok.form)):
                    continue
                lo, hi, si = 0, len(sent_starts) - 1, 0
                while lo <= hi:
                    mid = (lo + hi) // 2
                    if sent_starts[mid] <= tok.start:
                        si = mid; lo = mid + 1
                    else:
                        hi = mid - 1
                kiwi_result[si].append(tok.form)

            # 문장별로 regex 명사를 union 추가
            result: List[List[str]] = []
            for i, sent_obj in enumerate(sents_obj):
                kiwi_ns = kiwi_result[i]
                regex_ns = _regex_nouns(sent_obj.text)
                seen = {t.lower() for t in kiwi_ns}
                merged = list(kiwi_ns)
                for w in regex_ns:
                    if w.lower() not in seen:
                        merged.append(w)
                        seen.add(w.lower())
                result.append(merged)
            return result or [[]]
        except Exception:
            return [_regex_nouns(s) for s in _regex_sentences(text)]
