"""HermesAgent 비LLM Markdown 키워드 추출 — 파이프라인 오케스트레이션 + CLI.

  Markdown → 전처리 → (순차) 병렬 추출 → 정규화 → 앙상블 혼합
          → 중복 제거 → Query Builder → JSON

사용:
  python main.py note.md
  python main.py note.md --top 20 --out result.json --pretty
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from typing import Dict, List, Optional, Tuple

# 스크립트 실행 시 자기 디렉터리를 import 경로에 보장
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from common import DEFAULT_CONFIG
from ensemble import mix as mixer
from ensemble import normalize as norm
from ensemble import query_builder
from extractors import MEMBERS, entity_extract
from preprocess import preprocess
from tokenize_ko import Tokenizer


def _deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: Optional[str] = None) -> dict:
    """DEFAULT_CONFIG에 config.yaml(PyYAML 있을 때)을 덮어쓴다."""
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.yaml")
    if os.path.exists(path):
        try:
            import yaml  # type: ignore

            with open(path, "r", encoding="utf-8") as f:
                user = yaml.safe_load(f) or {}
            cfg = _deep_merge(cfg, user)
        except Exception:
            pass  # PyYAML 없음 → 기본값 사용
    return cfg


def extract_keywords(
    text: str,
    config: Optional[dict] = None,
    top_k: Optional[int] = None,
    use_kiwi: bool = True,
) -> dict:
    config = config or load_config()
    top_k = top_k or config["top_k"]

    doc = preprocess(text)
    tok = Tokenizer(
        use_kiwi=use_kiwi,
        full_text_kiwi=config.get("kiwi_full_text", False),
        dual_kiwi=config.get("kiwi_dual", False),
    )

    # 1) 추출 (순차) + 2) 모듈별 정규화
    member_norm: Dict[str, Dict[str, float]] = {}
    for name, fn in MEMBERS.items():
        member_norm[name] = norm.normalize(fn(doc, tok, config))
    entity_norm = norm.normalize(entity_extract(doc, tok, config))

    # 3) 앙상블 혼합 (norm_key 공간)
    mixed = mixer.mix(member_norm, config["weights"], entity_norm, config)

    # 4) 최종 정규화 + 랭킹
    if mixed:
        mmax = max(s for _, s in mixed.values()) or 1.0
        ranked: List[Tuple[str, float]] = sorted(
            ((surface, s / mmax) for surface, s in mixed.values()),
            key=lambda x: x[1],
            reverse=True,
        )
    else:
        ranked = []
    top = ranked[:top_k]

    keywords = [s for s, _ in top]
    queries = query_builder.build(keywords, doc.title, config, config.get("synonyms", {}))
    scores = {s: round(v, 4) for s, v in top}

    return {
        "keywords": keywords,
        "queries": queries,
        "scores": scores,
        "meta": {"tokenizer": tok.backend, "title": doc.title, "count": len(keywords)},
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="비LLM Markdown 키워드 추출")
    ap.add_argument("path", help="Markdown 파일 경로 ('-' 는 표준입력)")
    ap.add_argument("--top", type=int, default=None, help="상위 키워드 수")
    ap.add_argument("--out", default=None, help="결과 JSON 출력 파일")
    ap.add_argument("--no-kiwi", action="store_true", help="kiwipiepy 비활성(폴백 강제)")
    ap.add_argument("--kiwi-full", action="store_true",
                    help="body 전문도 kiwi로 처리 (한국어 최고품질, 느림)")
    ap.add_argument("--kiwi-dual", action="store_true",
                    help="kiwi + regex 병행: 두 토크나이저 명사 union (최고 recall)")
    ap.add_argument("--pretty", action="store_true", help="들여쓴 JSON 출력")
    args = ap.parse_args(argv)

    if args.path == "-":
        text = sys.stdin.read()
    else:
        with open(args.path, "r", encoding="utf-8") as f:
            text = f.read()

    cfg = load_config()
    if args.kiwi_full:
        cfg["kiwi_full_text"] = True
    if args.kiwi_dual:
        cfg["kiwi_dual"] = True
    result = extract_keywords(text, config=cfg, top_k=args.top, use_kiwi=not args.no_kiwi)
    out = json.dumps(result, ensure_ascii=False, indent=2 if args.pretty else None)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out)
        print(f"wrote {args.out} ({result['meta']['count']} keywords, "
              f"tokenizer={result['meta']['tokenizer']})")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
