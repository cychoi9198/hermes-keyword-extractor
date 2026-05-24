"""전처리: 검색 품질에 불필요한 요소 제거 + Markdown 구조 추출.

제거: 코드블록 / 인라인 코드 / URL / 이미지 / HTML / YAML frontmatter / 표 구분선
유지: 제목 / 리스트 / 굵은 글씨 / 강조 / 첫 문단 / 링크 텍스트
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from common import Doc

_FRONTMATTER_RE = re.compile(r"^﻿?---\r?\n.*?\r?\n---\r?\n", re.DOTALL)
_FENCE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_HTML_RE = re.compile(r"<[^>\n]+>")
_INLINE_CODE_RE = re.compile(r"`[^`]*`")
_EMPHASIS_RE = re.compile(r"\*\*|\*|__|_|~~|`")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_BULLET_RE = re.compile(r"^\s*[-*+]\s+(.*\S)\s*$")
_ORDERED_RE = re.compile(r"^\s*\d+[.)]\s+(.*\S)\s*$")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__")
_TABLE_SEP_RE = re.compile(r"^\s*\|?[\s:|+-]*-[-\s:|+]*\|?\s*$")


def _strip_inline_markup(line: str) -> str:
    line = _EMPHASIS_RE.sub("", line)
    return re.sub(r"\s+", " ", line).strip()


def _to_plain_line(line: str) -> str:
    """헤딩/리스트/인용/표 마커를 제거한 평문 라인."""
    m = _HEADING_RE.match(line)
    if m:
        return _strip_inline_markup(m.group(2))
    m = _BULLET_RE.match(line) or _ORDERED_RE.match(line)
    if m:
        return _strip_inline_markup(m.group(1))
    line = re.sub(r"^\s*>+\s?", "", line)          # blockquote
    line = line.replace("|", " ")                  # 표 셀 구분
    return _strip_inline_markup(line)


def preprocess(raw: str) -> Doc:
    # 1) frontmatter, 코드블록 제거
    md = _FRONTMATTER_RE.sub("", raw)
    md = _FENCE_RE.sub("\n", md)
    # 2) 마크업은 보존하되 노이즈 제거
    md = _IMAGE_RE.sub(" ", md)
    md = _LINK_RE.sub(r"\1", md)
    md = _URL_RE.sub(" ", md)
    md = _HTML_RE.sub(" ", md)
    md = _INLINE_CODE_RE.sub(" ", md)
    # 3) 표 구분선 라인 제거
    lines = [ln for ln in md.splitlines() if not _TABLE_SEP_RE.match(ln)]
    md = "\n".join(lines)

    # 4) 구조 추출
    headings: List[Tuple[int, str]] = []
    bullets: List[str] = []
    title: Optional[str] = None
    for ln in lines:
        hm = _HEADING_RE.match(ln)
        if hm:
            level = len(hm.group(1))
            text = _strip_inline_markup(hm.group(2))
            if text:
                headings.append((level, text))
                if title is None and level == 1:
                    title = text
            continue
        bm = _BULLET_RE.match(ln) or _ORDERED_RE.match(ln)
        if bm:
            t = _strip_inline_markup(bm.group(1))
            if t:
                bullets.append(t)
    if title is None and headings:
        title = headings[0][1]

    bold = [(_strip_inline_markup(a or b)) for a, b in _BOLD_RE.findall(md)]
    bold = [b for b in bold if b]

    # 5) 첫 문단 (헤딩/리스트가 아닌 연속 라인 블록)
    first_paragraph = ""
    block: List[str] = []
    for ln in lines:
        s = ln.strip()
        if not s:
            if block:
                break
            continue
        if _HEADING_RE.match(ln) or _BULLET_RE.match(ln) or _ORDERED_RE.match(ln):
            if block:
                break
            continue
        block.append(_to_plain_line(ln))
    first_paragraph = " ".join(b for b in block if b).strip()

    # 6) 통계 모듈용 평문
    text = "\n".join(_to_plain_line(ln) for ln in lines)
    text = re.sub(r"\n{2,}", "\n", text).strip()

    return Doc(
        raw=raw,
        text=text,
        md=md,
        title=title,
        headings=headings,
        bold=bold,
        bullets=bullets,
        first_paragraph=first_paragraph,
    )
