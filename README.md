# keyword_extractor — 비LLM Markdown 키워드 추출

HermesAgent용 오프라인 키워드 추출 Skill. LLM 없이 Markdown 문서에서 검색
최적화 키워드와 검색 쿼리를 생성한다.

```
Markdown → 전처리 → (순차) 다중 추출 → 정규화 → 앙상블 혼합
        → 중복 제거 → Query Builder → JSON
```

## 설치

**하드 의존성 없음** — stdlib만으로 동작한다(Python 3.9+). 선택적으로:

```bash
pip install kiwipiepy   # 한국어 형태소 분석 (Linux/Windows/macOS prebuilt wheel) — 품질↑
pip install pyyaml      # config.yaml 오버라이드 로드
```

둘 다 없어도 정규식 폴백 토크나이저와 내장 기본 설정으로 그대로 돌아간다.

## 사용

```bash
python main.py note.md                       # JSON 한 줄
python main.py note.md --pretty --top 20     # 들여쓴 JSON, 상위 20개
python main.py note.md --out result.json     # 파일로 저장
python main.py - < note.md                   # 표준입력
python main.py note.md --no-kiwi             # 폴백 토크나이저 강제
```

라이브러리로:

```python
from main import extract_keywords
result = extract_keywords(open("note.md", encoding="utf-8").read(), top_k=15)
# {"keywords": [...], "queries": [...], "scores": {...}, "meta": {...}}
```

> Windows 콘솔에서 한글이 깨져 보이면 출력 데이터가 아니라 콘솔 코드페이지 문제다.
> `--out` 으로 파일에 쓰면 UTF-8로 정상 저장된다. (`chcp 65001` 로 콘솔 전환 가능)

## 구조

```
keyword/
├─ main.py            # 파이프라인 오케스트레이션 + CLI + extract_keywords()
├─ preprocess.py      # 코드블록/URL/HTML/frontmatter 제거, 구조 파싱
├─ tokenize_ko.py     # kiwipiepy 래퍼 + 정규식 폴백
├─ common.py          # 공용 타입/기본설정/불용어/정규화 헬퍼
├─ config.yaml        # 가중치/임계값 (PyYAML 있을 때만 로드)
├─ extractors/        # markdown_struct, yake, rake, textrank, ngram, entity
├─ ensemble/          # normalize, mix, dedup, query_builder
└─ tests/             # sample.md + test_pipeline.py
```

## 설계 결정

- **순차 실행** — 목표 문서 크기(≤100KB)에서 Windows `multiprocessing`의 `spawn`
  오버헤드가 추출 비용보다 커서, 순차가 더 빠르다. 모듈 인터페이스는 동일해
  추후 스레드/프로세스 풀로 무변경 교체 가능.
- **YAKE로 TF-IDF 대체** — IDF는 코퍼스가 필요한데 단일 문서엔 없다. YAKE는
  단일 문서 통계만으로 동작한다.
- **플러그형 토크나이저** — kiwi 있으면 POS 기반 명사 추출(고품질), 없으면
  정규식 + 조사 제거 + 용언('다' 어미) 휴리스틱 폴백.
- **Entity는 부스트** — 앙상블 멤버가 아니라 가중 계수(×1.25)로 고유명사를
  끌어올리고, 멤버가 못 잡은 고유명사는 작은 floor로 보존한다.
- **앙상블 가중치**: markdown 0.30 · yake 0.25 · textrank 0.20 · rake 0.15 · ngram 0.10
- **중복 병합**: 정규화 키(소문자+조사제거) 그룹핑 + 소형 동의어 사전
  ("마크다운"↔"markdown"). 교차언어 임베딩 병합은 향후 과제.

## 성능 (측정값, 폴백 토크나이저)

| 입력 | 처리 시간 | 목표 |
| --- | --- | --- |
| 10 KB | ~24 ms | ≤ 50 ms |
| 100 KB | ~190 ms | ≤ 300 ms |

## 테스트

```bash
python tests/test_pipeline.py     # 또는: python -m pytest tests
```

## HermesAgent Skill 연동

`extract_keywords(text) -> dict` 가 진입점이다. HermesAgent의 Skill 실행 규약
(예: `hermes skill run keyword_extractor ./note.md`)에 맞춰 `main.py`의 CLI를
호출하거나 함수를 직접 import 하면 된다. 실제 등록 메타데이터(매니페스트) 포맷은
HermesAgent Skill 스펙에 맞춰 추가 필요.

## 향후 확장 (제안서)

BM25 보정 · FastText 임베딩 · 한국어 형태소(kiwi 기본 활성) · 문서 카테고리
분류 · RAG Chunk Summary · SQLite FTS / 벡터 DB 연동.
