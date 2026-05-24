---
name: keyword-extractor
description: "Markdown 문서에서 LLM/인터넷 없이 검색 최적화 키워드와 검색 쿼리를 추출한다. YAKE·RAKE·TextRank·N-Gram·Markdown 구조 앙상블, 한국어/영어 혼합 지원, 오프라인 동작."
version: 1.0.0
author: choi8919@naver.com
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [keyword-extraction, markdown, search, NLP, offline, RAG, indexing, Korean, YAKE, TextRank, RAKE]
    category: productivity
    related_skills: [memento-flashcards, systematic-debugging]
    requires_toolsets: [terminal, file]
---

# keyword-extractor

Markdown 문서 → 검색 최적화 키워드 + 검색 쿼리를 LLM·인터넷 없이 추출한다.
YAKE / RAKE / TextRank / N-Gram / Markdown 구조 5개 알고리즘을 앙상블로 혼합하고,
한국어(kiwipiepy 형태소 분석)와 영어·기술어를 함께 처리한다.

**핵심 특징:**
- 오프라인 완전 동작 (API 키 없음)
- Python stdlib만으로 동작 / `kiwipiepy` 있으면 한국어 품질↑
- 10KB → ~14ms / 100KB → ~86ms (하이브리드 토크나이저 기본값)
- JSON 출력: `keywords`, `queries`, `scores`

---

## 언제 사용하나

- Markdown 노트·Wiki·문서를 **검색 인덱싱** 하기 전 키워드 추출
- RAG 파이프라인에서 **청크 레이블링** 또는 **검색 쿼리 생성**
- 긴 문서의 **핵심 용어 요약** (LLM 호출 없이)
- SQLite FTS / 벡터 DB 연동 전 **키워드 전처리**
- 한국어·영어 혼합 기술 문서 처리

---

## 빠른 사용

```bash
# 기본 (상위 15개 키워드 + 쿼리)
python3 "${HERMES_SKILL_DIR}/main.py" ./note.md --pretty

# 키워드 수 조정
python3 "${HERMES_SKILL_DIR}/main.py" ./note.md --top 20 --pretty

# 결과를 파일로 저장
python3 "${HERMES_SKILL_DIR}/main.py" ./note.md --out keywords.json

# 표준입력에서 읽기
cat ./note.md | python3 "${HERMES_SKILL_DIR}/main.py" - --pretty

# 한국어 body도 kiwi로 처리 (고품질, 느림)
python3 "${HERMES_SKILL_DIR}/main.py" ./note.md --kiwi-full --pretty
```

---

## Hermes 도구로 호출

### terminal — 파일 처리

```python
terminal(command='python3 "${HERMES_SKILL_DIR}/main.py" ./doc.md --pretty')
```

결과를 변수에 담아 후속 처리:

```python
terminal(command='python3 "${HERMES_SKILL_DIR}/main.py" ./doc.md --out /tmp/kw.json && cat /tmp/kw.json')
```

### execute_code — 인라인 처리 (프로그래밍 접근)

여러 파일을 한 번에 처리하거나 결과를 파이썬 코드로 가공할 때 사용한다.
`${HERMES_SKILL_DIR}` 은 스킬 로드 시 실제 경로로 치환된다.

```python
execute_code('''
import sys, os, json, glob

sys.path.insert(0, r"${HERMES_SKILL_DIR}")
from main import extract_keywords

# 디렉터리 내 모든 .md 파일 처리
results = {}
for path in glob.glob("./docs/**/*.md", recursive=True):
    text = open(path, encoding="utf-8").read()
    r = extract_keywords(text, top_k=10)
    results[path] = r["keywords"]
    print(f"{path}: {r['keywords'][:5]}")

# 전체 결과를 하나의 JSON으로
print(json.dumps(results, ensure_ascii=False, indent=2))
''')
```

### file + terminal — 파일 읽기 후 처리

```python
# 파일 내용을 직접 읽어 처리
content = file(action="read", path="./README.md")
terminal(command=f'echo {repr(content)} | python3 "${HERMES_SKILL_DIR}/main.py" - --pretty')
```

---

## 출력 형식

```json
{
  "keywords": [
    "HermesAgent",
    "Markdown 구조",
    "TextRank",
    "키워드 추출",
    "검색 최적화"
  ],
  "queries": [
    "HermesAgent 키워드 추출 시스템 Markdown",
    "Markdown 구조 TextRank 키워드",
    "키워드 추출 검색 최적화 YAKE"
  ],
  "scores": {
    "HermesAgent": 1.0,
    "Markdown 구조": 0.94,
    "TextRank": 0.87
  },
  "meta": {
    "tokenizer": "kiwi",
    "title": "HermesAgent 키워드 추출 시스템",
    "count": 15
  }
}
```

- `keywords`: 점수 내림차순 정렬된 키워드 목록
- `queries`: 검색엔진용 조합 쿼리 (중복 토큰 없음)
- `scores`: 각 키워드의 정규화 점수 [0, 1]
- `meta.tokenizer`: `"kiwi"` (형태소 분석) 또는 `"regex"` (폴백)

---

## 설정

스킬 디렉터리의 `config.yaml` 에서 가중치와 동작을 조정할 수 있다.

```yaml
top_k: 15               # 상위 키워드 수

# 앙상블 가중치 (합 = 1.0)
weights:
  markdown: 0.30        # 제목·굵은글씨·리스트 (가장 중요)
  yake:     0.25        # 단일문서 통계 추출
  textrank: 0.20        # 단어 동시출현 그래프
  rake:     0.15        # 명사구 기반
  ngram:    0.10        # 단어 조합

entity_boost: 1.25      # 고유명사·기술어 부스트 계수

# 한국어 처리 모드
# false (기본): Markdown 구조만 kiwi → 빠름 (10KB ~14ms)
# true         : body 전체 kiwi    → 최고 품질, 느림
kiwi_full_text: false
```

---

## 전제 조건

- **Python 3.9+** (필수 — HermesAgent 내장 Python 사용 가능)
- `kiwipiepy` (선택, 권장 — 한국어 품질↑)
  ```bash
  pip install kiwipiepy
  ```
- 나머지 의존성 없음 (stdlib only)

kiwipiepy 미설치 시 자동으로 정규식 폴백 토크나이저를 사용한다.
영어·기술 용어 키워드 품질은 폴백에서도 동등하다.

---

## CLI 레퍼런스

```
python3 main.py <path> [options]

인수:
  path              Markdown 파일 경로 ('-' 는 표준입력)

옵션:
  --top N           상위 키워드 수 (기본: config.yaml의 top_k)
  --out FILE        결과 JSON을 파일로 저장
  --pretty          들여쓴 JSON 출력
  --no-kiwi         kiwipiepy 비활성 (폴백 강제)
  --kiwi-full       body 전체도 kiwi로 처리 (고품질, 느림)
```

---

## 규칙

1. **파일 경로는 항상 인용부호로 감싸라** — 경로에 공백·한글이 있을 수 있다.
2. **한국어 결과가 이상하면** `kiwipiepy` 설치 여부를 먼저 확인하라.
   `meta.tokenizer` 값이 `"kiwi"` 인지 확인.
3. **콘솔에 한글 깨짐이 보이면** 데이터 문제가 아니라 터미널 코드페이지 문제다.
   `--out` 으로 파일에 저장하면 UTF-8로 정상 출력된다.
4. **속도 vs 품질** — `kiwi_full_text: true` 는 한국어 body 품질을 높이지만
   10KB 기준 ~65ms 로 느려진다. RAG 파이프라인의 오프라인 배치 처리에만 권장.
5. **빈 문서 / 코드만 있는 문서** — 빈 `keywords: []` 를 반환하며 오류를 내지 않는다.
