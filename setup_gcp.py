"""
GCP 리소스 초기화 스크립트 (1회 실행)
- GCS 버킷 생성: 피드백 JSONL 저장용
- Discovery Engine 데이터 스토어 생성: RAG 검색용
"""

import os
from dotenv import load_dotenv
from google.cloud import storage
from google.cloud import discoveryengine_v1 as discoveryengine
from google.api_core.exceptions import AlreadyExists, NotFound

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
LOCATION = os.environ["GCP_LOCATION"]
DATA_STORE_ID = os.environ["DATA_STORE_ID"]
GCS_BUCKET_NAME = os.environ["GCS_BUCKET_NAME"]


def create_gcs_bucket():
    """피드백 JSONL 저장용 GCS 버킷 생성"""
    client = storage.Client(project=PROJECT_ID)
    try:
        bucket = client.get_bucket(GCS_BUCKET_NAME)
        print(f"[OK] GCS 버킷이 이미 존재합니다: gs://{GCS_BUCKET_NAME}")
    except NotFound:
        bucket = client.create_bucket(GCS_BUCKET_NAME, location=LOCATION)
        print(f"[Created] GCS 버킷 생성 완료: gs://{GCS_BUCKET_NAME}")
    return bucket


def create_data_store():
    """Discovery Engine 빈 데이터 스토어 생성 (global 엔드포인트, REST 전송)"""
    from google.api_core.client_options import ClientOptions

    # gRPC DNS 문제 회피를 위해 REST 전송 사용
    client_options = ClientOptions(
        api_endpoint="https://discoveryengine.googleapis.com"
    )
    client = discoveryengine.DataStoreServiceClient(
        transport="rest",
        client_options=client_options,
    )
    parent = f"projects/{PROJECT_ID}/locations/global/collections/default_collection"

    data_store = discoveryengine.DataStore(
        display_name="Translation Feedback Store",
        industry_vertical=discoveryengine.IndustryVertical.GENERIC,
        solution_types=[discoveryengine.SolutionType.SOLUTION_TYPE_SEARCH],
        content_config=discoveryengine.DataStore.ContentConfig.CONTENT_REQUIRED,
    )

    request = discoveryengine.CreateDataStoreRequest(
        parent=parent,
        data_store=data_store,
        data_store_id=DATA_STORE_ID,
    )

    try:
        operation = client.create_data_store(request=request)
        print(f"[Creating] 데이터 스토어 생성 중... (operation: {operation.operation.name})")
        result = operation.result(timeout=120)
        print(f"[Created] 데이터 스토어 생성 완료: {result.name}")
    except AlreadyExists:
        print(f"[OK] 데이터 스토어가 이미 존재합니다: {DATA_STORE_ID}")

    return DATA_STORE_ID


if __name__ == "__main__":
    print("=== GCP 리소스 초기화 시작 ===\n")
    create_gcs_bucket()
    print()
    create_data_store()
    print("\n=== 초기화 완료 ===")
