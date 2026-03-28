"""
피드백 재적재 파이프라인
- 확정된 번역 결과를 GCS에 JSONL로 업로드
- Discovery Engine 증분 임포트 트리거
- LangGraph 노드에서 호출하는 메인 함수 제공
"""

import json
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from google.cloud import storage
from google.cloud import discoveryengine_v1 as discoveryengine

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
GCS_BUCKET_NAME = os.environ["GCS_BUCKET_NAME"]
DATA_STORE_ID = os.environ["DATA_STORE_ID"]


def upload_feedback_to_gcs(state: dict) -> str:
    """번역 상태를 JSONL로 구조화하여 GCS에 업로드한다.

    Args:
        state: TranslationState 딕셔너리

    Returns:
        업로드된 GCS URI (gs://bucket/path)
    """
    now = datetime.now(timezone.utc)
    gcs_path = (
        f"feedback/{now.year}/{now.month:02d}/{now.day:02d}"
        f"/feedback_{now.strftime('%Y%m%d_%H%M%S_%f')}.jsonl"
    )

    evaluation = state.get("evaluation_report", {})

    # Discovery Engine이 인식할 수 있는 구조화 문서 형식
    document = {
        "id": f"feedback_{now.strftime('%Y%m%d%H%M%S%f')}",
        "structData": {
            "source_text": state.get("source_text", ""),
            "first_translation": state.get("first_translation", ""),
            "final_translation": state.get("current_translation", ""),
            "critic_report": state.get("critic_report", ""),
            "loop_count": state.get("loop_count", 0),
            "scores": evaluation.get("scores", {}),
            "refinement_gain": evaluation.get("refinement_gain", ""),
            "analyst_comment": evaluation.get("analyst_comment", ""),
            "average_score": _calc_average_score(evaluation.get("scores", {})),
            "created_at": now.isoformat(),
        },
        "content": {
            "mimeType": "application/json",
            "uri": f"gs://{GCS_BUCKET_NAME}/{gcs_path}",
        },
    }

    jsonl_content = json.dumps(document, ensure_ascii=False)

    client = storage.Client(project=PROJECT_ID)
    bucket = client.bucket(GCS_BUCKET_NAME)
    blob = bucket.blob(gcs_path)
    blob.upload_from_string(jsonl_content, content_type="application/jsonl")

    gcs_uri = f"gs://{GCS_BUCKET_NAME}/{gcs_path}"
    print(f"[GCS] 피드백 업로드 완료: {gcs_uri}")
    return gcs_uri


def trigger_import(gcs_uri: str) -> str:
    """Discovery Engine 증분 임포트를 트리거한다 (비동기, 블로킹 안함).

    Args:
        gcs_uri: JSONL 파일의 GCS URI

    Returns:
        임포트 오퍼레이션 이름
    """
    from google.api_core.client_options import ClientOptions

    client_options = ClientOptions(
        api_endpoint="https://discoveryengine.googleapis.com"
    )
    client = discoveryengine.DocumentServiceClient(
        transport="rest",
        client_options=client_options,
    )
    parent = (
        f"projects/{PROJECT_ID}/locations/global/collections/default_collection"
        f"/dataStores/{DATA_STORE_ID}/branches/default_branch"
    )

    request = discoveryengine.ImportDocumentsRequest(
        parent=parent,
        gcs_source=discoveryengine.GcsSource(
            input_uris=[gcs_uri],
            data_schema="document",
        ),
        reconciliation_mode=discoveryengine.ImportDocumentsRequest.ReconciliationMode.INCREMENTAL,
    )

    operation = client.import_documents(request=request)
    print(f"[Import] 증분 임포트 트리거 완료 (operation: {operation.operation.name})")
    # 비동기: 완료를 기다리지 않음
    return operation.operation.name


def reload_feedback(state: dict) -> dict:
    """GCS 업로드 + 재색인을 조합한 메인 함수. LangGraph 노드에서 호출.

    Args:
        state: TranslationState 딕셔너리

    Returns:
        feedback_status를 포함한 상태 업데이트 딕셔너리
    """
    try:
        gcs_uri = upload_feedback_to_gcs(state)
        operation_name = trigger_import(gcs_uri)
        return {
            "feedback_status": f"uploaded:{gcs_uri}|import:{operation_name}"
        }
    except Exception as e:
        print(f"[Error] 피드백 재적재 실패: {e}")
        return {
            "feedback_status": f"error:{str(e)}"
        }


def _calc_average_score(scores: dict) -> float:
    """점수 딕셔너리의 평균을 계산한다."""
    if not scores:
        return 0.0
    values = [v for v in scores.values() if isinstance(v, (int, float))]
    if not values:
        return 0.0
    return round(sum(values) / len(values), 2)
