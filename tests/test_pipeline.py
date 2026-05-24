"""엔드투엔드 단위 테스트 (의존성 없이 stdlib만으로 동작 확인).

실행:  python tests/test_pipeline.py   또는   python -m pytest tests
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from common import norm_key, strip_josa
from main import extract_keywords
from preprocess import preprocess

SAMPLE = open(os.path.join(ROOT, "tests", "sample.md"), encoding="utf-8").read()


def test_preprocess_removes_noise():
    doc = preprocess(SAMPLE)
    assert "print(" not in doc.text          # 코드블록 제거
    assert "example.com" not in doc.text     # URL 제거
    assert "title:" not in doc.text          # frontmatter 제거
    assert doc.title == "HermesAgent 키워드 추출 시스템"
    assert any("Markdown 구조" in b for b in doc.bold)


def test_strip_josa():
    assert strip_josa("데이터를") == "데이터"
    assert strip_josa("시스템의") == "시스템"
    assert strip_josa("Markdown") == "Markdown"


def test_norm_key_merges_synonyms():
    syn = {"마크다운": "markdown"}
    assert norm_key("마크다운", syn) == "markdown"
    assert norm_key("Markdown", syn) == "markdown"


def test_extract_basic():
    r = extract_keywords(SAMPLE, top_k=15, use_kiwi=False)
    assert r["keywords"], "키워드가 비어 있으면 안 됨"
    assert len(r["keywords"]) <= 15
    assert all(k in r["scores"] for k in r["keywords"])
    # 점수는 [0,1] 범위, 내림차순
    vals = [r["scores"][k] for k in r["keywords"]]
    assert vals == sorted(vals, reverse=True)
    assert 0.0 <= vals[-1] <= vals[0] <= 1.0


def test_entity_preserved():
    r = extract_keywords(SAMPLE, top_k=20, use_kiwi=False)
    joined = " ".join(r["keywords"]).lower()
    assert "hermesagent" in joined.replace(" ", "") or "hermes" in joined


def test_queries_built():
    r = extract_keywords(SAMPLE, top_k=15, use_kiwi=False)
    assert isinstance(r["queries"], list)
    assert all(len(q.split()) >= 2 for q in r["queries"])


def test_empty_input():
    r = extract_keywords("", use_kiwi=False)
    assert r["keywords"] == []
    assert r["queries"] == []


def _run():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
        passed += 1
    print(f"\n{passed}/{len(fns)} passed")


if __name__ == "__main__":
    _run()
