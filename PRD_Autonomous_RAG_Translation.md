# [PRD] 피드백 루프 기반 자율 진화형 도메인 특화 RAG 시스템

## 1. 프로젝트 개요
*   **프로젝트명:** Non-parametric Continuous Learning 기반 자율 진화 번역 시스템
*   **목적:** 모델 파라미터 업데이트(SFT/RLHF) 없이, 사용자 피드백을 Context DB에 동적으로 재적재하고 멀티 에이전트 워크플로우를 통해 번역 품질을 지속적으로 개선하는 시스템 구축
*   **핵심 가치:** 고비용의 파인튜닝 없이도 도메인 특화 지식 및 사용자 선호도를 실시간으로 반영하는 비모수적 연속 학습 체계 구현

## 2. 주요 에이전트 설계 및 요구사항

### 2.1. Translate Agent (번역 에이전트)
*   **역할:** 동적 RAG 컨텍스트를 활용한 1차 번역본 생성
*   **핵심 기능:**
    *   입력 쿼리와 유사한 과거 번역 사례 및 피드백 데이터(A -> B 수정 이력 등)를 Vertex AI Search에서 검색
    *   검색된 피드백을 Few-shot 프롬프트에 동적으로 주입하여 '도메인 특화 뉘앙스'가 반영된 초안 생성
*   **System Prompt 예시:**
    ```markdown
    당신은 도메인 특화 지식을 갖춘 전문 번역가입니다. 
    제공된 [RAG Context]의 유사 번역 사례와 [Glossary]를 엄격히 준수하여 원문을 번역하십시오.
    단순한 직역보다 해당 산업군에서 실제로 사용하는 자연스러운 표현을 우선시하며, 
    과거 피드백 이력이 있다면 해당 수정 사항을 이번 번역에 즉각 반영하십시오.
    ```
*   **입력:** 원문, 검색된 유사 피드백 컨텍스트(Vertex AI Search 결과)
*   **출력:** 1차 번역 후보안

### 2.2. Critic Agent (비평 에이전트)
*   **역할:** 생성된 번역본의 오류 진단 및 품질 분석
*   **핵심 기능:**
    *   정해진 평가 기준(오역, 용어 미준수, 유창성, 스타일 불일치 등)에 따른 정성적 평가
    *   발견된 오류의 심각도(Minor, Major, Critical) 분류 및 구체적인 수정 가이드라인 제시
*   **System Prompt 예시:**
    ```markdown
    당신은 번역 품질을 검수하는 언어 전문가(Linguistic Reviewer)입니다. 
    [원문]과 [1차 번역본]을 대조하여 다음 기준에 따라 비평하십시오.
    1. Accuracy: 의미 왜곡이나 누락이 있는가?
    2. Terminology: 제공된 용어집을 준수했는가?
    3. Style: 타겟 독자에게 적합한 톤앤매너인가?
    오류 발견 시 심각도(Critical/Major/Minor)를 명시하고, 구체적인 수정 방향을 제시하십시오.
    ```
*   **입력:** 1차 번역본, 원문, 도메인 용어집(Glossary)
*   **출력:** 오류 진단 리포트 및 수정 제안 사항

### 2.3. Refine Agent (교정 에이전트)
*   **역할:** 비평 에이전트의 피드백을 바탕으로 번역본 수정 및 최적화
*   **핵심 기능:**
    *   Critic Agent가 제시한 가이드라인을 준수하여 번역본 재작성
    *   최대 3회 반복(Loop)을 통해 품질 임계치 도달 시도
*   **System Prompt 예시:**
    ```markdown
    당신은 전문 번역 에디터입니다. 
    [Critic Agent의 비평 리포트]를 완벽하게 반영하여 번역본을 수정하십시오.
    당신의 목표는 비평에서 지적된 모든 오류를 해결하는 동시에, 
    전체 문장의 유창성을 해치지 않는 것입니다. 
    지적되지 않은 부분이라도 더 나은 표현이 있다면 개선하되, 원문의 의미를 훼손하지 마십시오.
    ```
*   **입력:** 이전 단계 번역본, Critic Agent의 비평 리포트
*   **출력:** 최종 수정된 번역본

### 2.4. Evaluation Agent (평가 에이전트)
*   **역할:** 최종 결과물의 정량적/정성적 품질 검증 및 시스템 진화 성과 측정
*   **핵심 기능:**
    *   **정량 지표 산출:** BLEU, ROUGE(어휘적), COMET, BERTScore(의미론적) 지표 자동 계산
    *   **정성 평가 (Linguistic Evaluation):** 사전에 정의된 5단계 스케일 평가 항목에 따른 분석
    *   **Self-Correction 유효성 판정:** 1차 번역본 대비 최종 수정본의 지표 향상 폭을 비교하여 Self-Refinement 과정의 효율성 검증
    *   **피드백 적재 대상 선별:** DB에 재적재할 가치가 높은 '고품질 피드백 데이터' 후보군 필터링 (RELOAD_CONFIRMED 신호 생성)

*   **평가 항목 (Evaluation Schema):**
    1.  **Faithfulness (충실성):** 원문의 핵심 의미가 누락되거나 왜곡되지 않았는가? (1-5점)
    2.  **Fluency (유창성):** 타겟 언어의 문법이 정확하고 문장이 자연스러운가? (1-5점)
    3.  **Term Consistency (용어 일관성):** 제공된 Glossary의 용어를 정확히 사용했는가? (1-5점)
    4.  **Style Match (스타일 적합성):** 도메인 특화 톤앤매너를 유지하고 있는가? (1-5점)
    5.  **Refinement Gain (개선도):** 1차 번역 대비 최종본이 유의미하게 개선되었는가? (High/Medium/Low)

*   **System Prompt 예시:**
    ```markdown
    당신은 번역 시스템 성능 분석가입니다. 
    제공된 [최종 번역본]을 [원문] 및 [기준 번역]과 대조하여 다음 JSON 형식으로 평가하십시오.
    - scores: {faithfulness: int, fluency: int, terminology: int, style: int}
    - refinement_gain: "High" | "Medium" | "Low"
    - reload_confirmed: boolean (모든 점수가 4점 이상이고 개선도가 High인 경우에만 true)
    - analyst_comment: "수정 과정에서 어떤 핵심적 개선이 있었는지 기술"
    ```
*   **입력:** 최종 번역본, 기준 번역(Ground Truth), 1차 번역본
*   **출력:** 구조화된 품질 검증 리포트 (JSON 형식)

## 3. 핵심 메커니즘 및 기술 스택

### 3.1. 피드백 재적재 (Feedback Re-loading)
*   **프로세스:** 전문가가 수정한 최종본을 구조화된 데이터(원문, 오역본, 수정본, 수정 이유)로 변환하여 Vertex AI Search 인덱스에 저장
*   **데이터 업데이트:** GCS 또는 BigQuery를 통해 Vertex AI Search 데이터 소스 업데이트 및 재색인 로직 구현

### 3.2. 인프라 및 모델
*   **LLM:** Google Cloud Vertex AI (Gemini 1.5 Pro / Flash 기준)
*   **RAG:** Vertex AI Search (Enterprise Search)
*   **데이터 관리:** Google Cloud Storage (GCS) 및 BigQuery
*   **Orchestration:** LangGraph (Stateful Multi-Agent Framework)

### 3.3. LangGraph 기반 에이전트 오케스트레이션 전략
4개의 에이전트가 단방향이 아닌, 품질 기반의 **'자기 교정형 순환 구조(Self-Correction Loop)'**로 작동하도록 오케스트레이션합니다.

#### 3.3.1. 에이전트 간 워크플로우 (Visual Logic)
```mermaid
graph TD
    START((Translation Request)) --> T[Translate Agent: Draft]
    T --> C{Critic Agent: Review}
    C -- "오류 발견 & 루프 < 3" --> R[Refine Agent: Edit]
    R --> C
    C -- "품질 만족 OR 루프 = 3" --> E[Evaluation Agent: Final Check]
    E -- "RELOAD_CONFIRMED = True" --> DB[(Vertex AI Search Index)]
    E --> END((Final Translation Delivery))
```

#### 3.3.2. 단계별 상세 오케스트레이션 로직
1.  **초안 생성 단계 (Translate Node):**
    *   **Trigger:** 원문 입력.
    *   **Action:** Vertex AI Search를 통해 유사 사례 검색 -> Prompt 주입 -> Gemini 1.5 Pro 기반 1차 번역본 생성.
    *   **State:** `current_translation`에 1차본 저장, `loop_count` 초기화(0).

2.  **비판적 검토 단계 (Critic Node):**
    *   **Trigger:** 새로운 번역본 생성 완료.
    *   **Action:** 원문과 번역본 대조 분석 -> 오류 유형별 리포트 생성 -> `is_satisfactory` 판정.
    *   **State:** `critic_report` 업데이트, `is_satisfactory` 설정.

3.  **수정 및 최적화 단계 (Refine Node - Loop):**
    *   **Trigger:** `is_satisfactory`가 False이고 루프 횟수 남아있을 때.
    *   **Action:** 이전 번역본 + 비평 리포트 수신 -> 지적 사항 반영하여 재번역.
    *   **State:** `current_translation` 교체, `loop_count` + 1.

4.  **최종 검증 및 피드백 루프 완성 (Evaluation Node):**
    *   **Trigger:** 루프 탈출 조건 만족 시.
    *   **Action:** 1차본과 최종본 비교 -> 지표 측정 -> `reload_confirmed` 판단.
    *   **Final Output:** 최종 번역본 제공 및 `reload_confirmed`가 True일 경우 GCS/BigQuery를 거쳐 Vertex AI Search 인덱스에 자동 적재.

#### 3.3.3. 오케스트레이션 핵심 규칙
*   **회복 탄력성(Resilience):** 최대 루프 3회 제한.
*   **상태 보존성(Statefulness):** 에이전트 간 비평 리포트 및 번역 상태 공유.
*   **데이터 선순환(Flywheel):** 검증된 데이터만 Vertex AI Search에 재적재하여 검색 품질 향상.

## 4. 수행 단계 (Roadmap)
1.  **Phase 1 (Data):** GCP 환경 설정 및 Vertex AI Search 인덱스 초기화
2.  **Phase 2 (Agent Dev):** Gemini 및 Vertex AI Search SDK 기반 에이전트 구현
3.  **Phase 3 (Integration):** LangGraph를 이용한 GCP 에이전트 워크플로우 체이닝
4.  **Phase 4 (Validation):** 루프 횟수 및 모델 성능 비교 실험

## 5. 기대 효과
*   **실시간 최적화:** GCP 에코시스템 기반 신속한 데이터 업데이트 및 반영
*   **비용 절감:** 파인튜닝 없이 고도화된 RAG 및 Gemini 모델 활용으로 품질 확보

## 6. 개발 및 실행 가이드

### 6.1. 환경 구성
```bash
pip install langgraph langchain-core langchain-google-vertexai google-cloud-discoveryengine python-dotenv
```

### 6.2. 로컬 개발 서버 실행
```bash
langgraph dev
```

### 6.3. 주요 설정 및 파일
- **`langgraph.json`**: 프로젝트 설정
- **`.env`**: `GOOGLE_APPLICATION_CREDENTIALS`, `GCP_PROJECT_ID`, `GCP_LOCATION` 등 관리
