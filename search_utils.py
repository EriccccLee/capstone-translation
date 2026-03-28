"""
Vertex AI Search (Discovery Engine) 검색 유틸리티
- 유사 번역 사례 검색
- 검색 결과를 프롬프트 삽입용 문자열로 포맷팅
- 데이터 스토어가 비어있으면 빈 리스트 반환 (graceful fallback)
"""

import os
from dotenv import load_dotenv
from google.cloud import discoveryengine_v1 as discoveryengine
from google.api_core.exceptions import GoogleAPICallError

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
DATA_STORE_ID = os.environ["DATA_STORE_ID"]

SERVING_CONFIG = (
    f"projects/{PROJECT_ID}/locations/global/collections/default_collection"
    f"/dataStores/{DATA_STORE_ID}/servingConfigs/default_serving_config"
)


def search_similar_translations(query: str, page_size: int = 3) -> list[dict]:
    """Discovery Engine에서 유사 번역 사례를 검색하여 반환한다.

    Args:
        query: 검색 쿼리 (원문 텍스트)
        page_size: 반환할 결과 수

    Returns:
        유사 번역 사례 딕셔너리 리스트.
        데이터 스토어가 비었거나 오류 시 빈 리스트 반환.
    """
    try:
        from google.api_core.client_options import ClientOptions

        client_options = ClientOptions(
            api_endpoint="https://discoveryengine.googleapis.com"
        )
        client = discoveryengine.SearchServiceClient(
            transport="rest",
            client_options=client_options,
        )

        request = discoveryengine.SearchRequest(
            serving_config=SERVING_CONFIG,
            query=query,
            page_size=page_size,
        )

        response = client.search(request=request)

        results = []
        for result in response.results:
            doc = result.document
            doc_data = {}
            if doc.struct_data:
                for key, value in doc.struct_data.items():
                    doc_data[key] = value
            if doc.derived_struct_data:
                for key, value in doc.derived_struct_data.items():
                    doc_data[key] = value
            if doc_data:
                results.append(doc_data)

        return results

    except GoogleAPICallError:
        # 데이터 스토어가 비었거나 아직 인덱싱이 안 된 경우
        return []
    except Exception:
        # 기타 예외도 graceful fallback
        return []


def format_rag_context(search_results: list[dict]) -> str:
    """검색 결과를 프롬프트 삽입용 문자열로 포맷팅한다.

    Args:
        search_results: search_similar_translations()의 반환값

    Returns:
        프롬프트에 삽입할 수 있는 포맷팅된 문자열.
        결과가 없으면 빈 문자열 반환.
    """
    if not search_results:
        return ""

    lines = ["[RAG Context - 유사 번역 사례]"]
    for i, result in enumerate(search_results, 1):
        source = result.get("source_text", "N/A")
        translation = result.get("final_translation", "N/A")
        score = result.get("average_score", "N/A")
        comment = result.get("analyst_comment", "")

        lines.append(f"\n--- 사례 {i} ---")
        lines.append(f"원문: {source}")
        lines.append(f"번역: {translation}")
        lines.append(f"품질 점수: {score}")
        if comment:
            lines.append(f"분석: {comment}")

    return "\n".join(lines)
