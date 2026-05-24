"""병렬 추출 모듈 레지스트리.

각 모듈은 extract(doc, tok, config) -> dict[str, float] 를 구현한다.
실행은 main에서 순차로 돌지만, 인터페이스가 동일하므로 추후 스레드/프로세스
풀로 교체해도 호출부 변경이 없다.
"""
from extractors import entity, markdown_struct, ngram, rake, textrank, yake

# 앙상블 멤버 (config weights 키와 일치)
MEMBERS = {
    "markdown": markdown_struct.extract,
    "yake": yake.extract,
    "textrank": textrank.extract,
    "rake": rake.extract,
    "ngram": ngram.extract,
}

# 부스트 신호 (멤버 아님)
entity_extract = entity.extract

__all__ = ["MEMBERS", "entity_extract"]
