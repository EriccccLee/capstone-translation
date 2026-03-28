# GCP Vertex AI 기반 자율 진화형 번역 시스템 구축 TODO List

> **전제 조건:** GCP 서비스 계정 JSON이 `GOOGLE_APPLICATION_CREDENTIALS` 환경변수로 등록 완료
> **현재 상태:** LangGraph 4-에이전트 워크플로우 골격 구현 완료 (`translation_workflow.py`), LLM은 Claude → Gemini 전환 필요

---

## Phase 1: GCP 인프라 및 환경 설정 (Setup)

### 1-1. GCP 프로젝트 권한 확인
- [x] 서비스 계정 JSON 발급 및 `GOOGLE_APPLICATION_CREDENTIALS` 환경변수 등록
- [ ] 서비스 계정에 필요한 IAM 역할 확인/부여
    - [ ] `Discovery Engine Admin` (Vertex AI Search 데이터 스토어 관리)
    - [ ] `Vertex AI User` (Gemini 모델 호출)
    - [ ] `Storage Object Admin` (GCS 버킷 읽기/쓰기 — 피드백 재적재용)
- [ ] GCP 콘솔에서 API 활성화
    - [ ] Vertex AI API
    - [ ] Discovery Engine API (Vertex AI Search)
    - [ ] Cloud Storage API

### 1-2. Vertex AI Search 데이터 스토어 초기 구축
- [ ] GCS 버킷 생성 (예: `gs://{PROJECT_ID}-translation-feedback/`)
- [ ] 초기 번역 데이터셋 준비 및 업로드
    - [ ] `dataset.xlsx` → JSONL 변환 (필드: `source_text`, `translated_text`, `domain`, `feedback_history`)
    - [ ] `ko2en_it_and_tech_2_validation.csv` 중 샘플 데이터 JSONL 변환
    - [ ] GCS 버킷에 업로드
- [ ] Discovery Engine 데이터 스토어 생성
    - [ ] GCP 콘솔 또는 `google-cloud-discoveryengine` SDK로 생성
    - [ ] App Type: **Search**, Data Source: GCS 버킷 연결
    - [ ] 인덱싱 완료 확인

### 1-3. 환경 변수 및 의존성 설정
- [ ] `.env` 파일 업데이트
    ```
    GCP_PROJECT_ID=your-project-id
    GCP_LOCATION=global
    DATA_STORE_ID=your-data-store-id
    GCS_BUCKET_NAME=your-bucket-name
    ```
- [ ] `langgraph.json` 의존성 업데이트
    ```json
    {
      "dependencies": [
        "langgraph",
        "langchain-core",
        "langchain-google-vertexai",
        "google-cloud-discoveryengine",
        "google-cloud-storage",
        "python-dotenv",
        "sacrebleu",
        "bert-score"
      ]
    }
    ```

---

## Phase 2: 에이전트 핵심 로직 구현 (Agent Dev)

### 2-1. LLM 전환: Claude → Gemini
- [ ] `translation_workflow.py`에서 모델 교체
    ```python
    # 변경 전
    from langchain_anthropic import ChatAnthropic
    model = ChatAnthropic(model="claude-3-5-sonnet-20240620")

    # 변경 후
    from langchain_google_vertexai import ChatVertexAI
    model = ChatVertexAI(
        model="gemini-2.5-flash",
        project=os.getenv("GCP_PROJECT_ID"),
        location=os.getenv("GCP_LOCATION", "us-central1"),
    )
    ```

### 2-2. Vertex AI Search 검색 유틸리티 구현
- [ ] `search_utils.py` 신규 생성
    - [ ] `google.cloud.discoveryengine_v1` 클라이언트로 검색 함수 구현
    - [ ] 입력 원문 → Vertex AI Search 쿼리 → 유사 번역 사례 + 피드백 이력 반환
    - [ ] 검색 결과를 프롬프트 삽입용 문자열로 포맷팅하는 헬퍼 함수

### 2-3. Translate Agent — RAG 통합
- [ ] `translate_node()`에 검색 유틸리티 연동
    - [ ] 원문으로 Vertex AI Search 호출 → 유사 사례 검색
    - [ ] 검색 결과를 `[RAG Context]` 블록으로 시스템 프롬프트에 동적 삽입
- [ ] `TranslationState`에 `rag_context: str` 필드 추가

### 2-4. Critic Agent — Structured Output
- [ ] Gemini Structured Output으로 JSON 스키마 강제
    ```python
    # 응답 스키마 예시
    {
        "errors": [{"type": str, "severity": str, "description": str, "suggestion": str}],
        "overall_verdict": "PASS" | "FAIL",
        "scores": {"accuracy": int, "terminology": int, "fluency": int, "style": int}
    }
    ```
- [ ] `critic_node()` 응답 파싱 로직을 JSON 기반으로 변경

### 2-5. Refine Agent — 비평 반영 교정
- [ ] 현재 구현 유지하되, Critic의 JSON 구조화 출력을 활용하도록 프롬프트 개선
- [ ] 심각도별(Critical → Major → Minor) 순서로 수정 우선순위 반영

### 2-6. Evaluation Agent — 정량 지표 + 재적재 판정
- [ ] `sacrebleu` 라이브러리로 BLEU 스코어 계산
- [ ] `bert-score` 라이브러리로 BERTScore 계산
- [ ] Gemini Structured Output으로 평가 리포트 JSON 강제
    ```python
    {
        "scores": {"faithfulness": int, "fluency": int, "terminology": int, "style": int},
        "bleu": float,
        "bert_score": float,
        "refinement_gain": "High" | "Medium" | "Low",
        "reload_confirmed": bool,
        "analyst_comment": str
    }
    ```
- [ ] `reload_confirmed` 판정 로직: 모든 정성 점수 >= 4 AND refinement_gain == "High"

---

## Phase 3: LangGraph 워크플로우 고도화 (Orchestration)

### 3-1. 상태 스키마 확장
- [ ] `TranslationState` 확장
    ```python
    class TranslationState(TypedDict):
        source_text: str
        current_translation: str
        first_translation: str
        rag_context: str              # 추가: RAG 검색 결과
        critic_report: dict           # 변경: str → dict (JSON)
        loop_count: int
        is_satisfactory: bool
        evaluation_report: dict
        reload_confirmed: bool
        feedback_data: dict           # 추가: 재적재용 데이터
    ```

### 3-2. LangGraph Checkpoint 상태 보존
- [ ] `MemorySaver` 또는 `SqliteSaver`로 체크포인트 설정
- [ ] 실행 중단 시 이전 상태에서 재개 가능하도록 구성

### 3-3. 에러 핸들링
- [ ] Gemini API Quota 초과 시 Exponential Backoff 재시도 (`tenacity` 또는 수동 구현)
- [ ] Vertex AI Search 응답 없음 시 RAG 없이 fallback 번역 수행

---

## Phase 4: 피드백 루프 및 데이터 재적재 (Feedback Loop)

### 4-1. Feedback Re-loading 파이프라인 구현
- [ ] `feedback_loader.py` 신규 생성
    - [ ] `reload_confirmed == True` 시 실행되는 함수
    - [ ] 피드백 데이터 구조화:
        ```json
        {
            "source_text": "원문",
            "initial_translation": "1차 번역",
            "final_translation": "최종 번역",
            "critic_feedback": "비평 요약",
            "correction_reason": "수정 이유",
            "domain": "도메인",
            "timestamp": "ISO 8601"
        }
        ```
    - [ ] `google-cloud-storage`로 JSONL 파일 GCS 업로드
    - [ ] Discovery Engine `import_documents` API로 재색인 트리거

### 4-2. LangGraph 워크플로우에 피드백 노드 추가
- [ ] `feedback_node()` 추가: evaluate → (reload_confirmed) → feedback → END
- [ ] 조건부 엣지: `reload_confirmed == False`이면 feedback 노드 스킵
    ```
    evaluate → should_reload → feedback_node → END
                             → END (스킵)
    ```

### 4-3. 데이터 품질 관리 (선택)
- [ ] BigQuery 연동으로 번역 이력 적재 (품질 트렌드 분석용)
- [ ] 재적재 데이터 누적량 모니터링

---

## Phase 5: 검증 및 벤치마크 (Validation)

### 5-1. RAG 효과 검증
- [ ] 동일 원문 세트에 대해 RAG 적용 전/후 번역 품질 비교
    - [ ] 조건 A: RAG 없이 Gemini만으로 번역
    - [ ] 조건 B: Vertex AI Search RAG 적용 번역
    - [ ] BLEU, BERTScore, 정성 평가 점수 비교

### 5-2. Self-Correction Loop 효과 검증
- [ ] 루프 횟수별 품질 변화 추적 (0회 vs 1회 vs 2회 vs 3회)
- [ ] 루프 수렴 속도 분석

### 5-3. 피드백 재적재 효과 검증
- [ ] 재적재 전/후 동일 도메인 번역 품질 비교
- [ ] 재적재 데이터 누적에 따른 품질 향상 트렌드

### 5-4. 전체 파이프라인 성능
- [ ] End-to-End Latency 측정 (원문 입력 → 최종 번역 출력)
- [ ] Gemini 2.5 Flash vs Pro 비용/품질 트레이드오프 비교

---

## 구현 우선순위 요약

| 순서 | 작업 | 난이도 | 의존성 |
|------|------|--------|--------|
| 1 | Phase 1-1: IAM 역할 + API 활성화 | 낮음 | 없음 |
| 2 | Phase 2-1: LLM Claude → Gemini 전환 | 낮음 | Phase 1-1 |
| 3 | Phase 1-2: GCS + Vertex AI Search 데이터 스토어 | 중간 | Phase 1-1 |
| 4 | Phase 2-2: 검색 유틸리티 구현 | 중간 | Phase 1-2 |
| 5 | Phase 2-3~2-6: 에이전트 로직 보강 | 중간 | Phase 2-1, 2-2 |
| 6 | Phase 3: 워크플로우 고도화 | 중간 | Phase 2 전체 |
| 7 | Phase 4: 피드백 재적재 루프 | 높음 | Phase 3 |
| 8 | Phase 5: 벤치마크 | 중간 | Phase 4 |
