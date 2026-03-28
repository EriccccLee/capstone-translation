import os
from typing import TypedDict, Optional
from dotenv import load_dotenv

from pydantic import BaseModel, Field
from langchain_google_vertexai import ChatVertexAI
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from search_utils import search_similar_translations, format_rag_context
from feedback_loader import reload_feedback

load_dotenv()

# ---------------------------------------------------------------------------
# Pydantic 모델 — Gemini Structured Output용
# ---------------------------------------------------------------------------

class CriticError(BaseModel):
    category: str = Field(description="오류 유형: Accuracy | Terminology | Style")
    severity: str = Field(description="심각도: Critical | Major | Minor")
    location: str = Field(description="오류가 발견된 원문/번역문 위치")
    suggestion: str = Field(description="구체적인 수정 방향")


class CriticReport(BaseModel):
    is_pass: bool = Field(description="번역이 완벽한 경우 true")
    errors: list[CriticError] = Field(default_factory=list, description="발견된 오류 목록")
    summary: str = Field(description="비평 요약")


class EvaluationScores(BaseModel):
    faithfulness: int = Field(ge=1, le=5, description="충실도 (1-5)")
    fluency: int = Field(ge=1, le=5, description="유창성 (1-5)")
    terminology: int = Field(ge=1, le=5, description="용어 정확성 (1-5)")
    style: int = Field(ge=1, le=5, description="스타일 적합성 (1-5)")


class EvaluationReport(BaseModel):
    scores: EvaluationScores
    refinement_gain: str = Field(description="개선도: High | Medium | Low")
    reload_confirmed: bool = Field(
        description="모든 점수가 4점 이상이고 개선도가 High인 경우에만 true"
    )
    analyst_comment: str = Field(description="수정 과정에서의 핵심적 개선 사항 기술")


# ---------------------------------------------------------------------------
# 상태 정의
# ---------------------------------------------------------------------------

class TranslationState(TypedDict):
    source_text: str
    current_translation: str
    first_translation: str
    critic_report: str
    loop_count: int
    is_satisfactory: bool
    evaluation_report: dict
    reload_confirmed: bool
    rag_context: str
    feedback_status: str


# ---------------------------------------------------------------------------
# 모델 설정 — Gemini 2.5 Flash via Vertex AI
# ---------------------------------------------------------------------------

GCP_PROJECT = os.environ.get("GCP_PROJECT_ID", "o-aihub-gcp")
GCP_LOCATION = os.environ.get("GCP_LOCATION", "us-central1")

base_model = ChatVertexAI(
    model="gemini-2.5-flash",
    project=GCP_PROJECT,
    location=GCP_LOCATION,
    temperature=0.3,
    max_tokens=4096,
    api_transport="rest",
)

critic_model = ChatVertexAI(
    model="gemini-2.5-flash",
    project=GCP_PROJECT,
    location=GCP_LOCATION,
    temperature=0.1,
    max_tokens=4096,
    api_transport="rest",
)

evaluation_model = ChatVertexAI(
    model="gemini-2.5-flash",
    project=GCP_PROJECT,
    location=GCP_LOCATION,
    temperature=0.0,
    max_tokens=4096,
    api_transport="rest",
)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------

def translate_node(state: TranslationState):
    """1차 번역본 생성 에이전트 — RAG 컨텍스트 동적 주입"""
    source_text = state["source_text"]

    # Vertex AI Search에서 유사 번역 사례 검색
    search_results = search_similar_translations(source_text)
    rag_context = format_rag_context(search_results)

    system_prompt = """당신은 도메인 특화 지식을 갖춘 전문 번역가입니다.
제공된 [RAG Context]의 유사 번역 사례와 [Glossary]를 엄격히 준수하여 원문을 번역하십시오.
단순한 직역보다 해당 산업군에서 실제로 사용하는 자연스러운 표현을 우선시하며,
과거 피드백 이력이 있다면 해당 수정 사항을 이번 번역에 즉각 반영하십시오.
번역문만 출력하십시오."""

    user_content = f"{rag_context}\n\n다음 원문을 번역하십시오:\n\n{source_text}" if rag_context else f"다음 원문을 번역하십시오:\n\n{source_text}"

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_content),
    ]

    response = base_model.invoke(messages)
    translation = response.content

    return {
        "current_translation": translation,
        "first_translation": translation,
        "loop_count": 0,
        "rag_context": rag_context,
    }


def critic_node(state: TranslationState):
    """번역 품질 비평 에이전트 — Structured Output으로 JSON 스키마 강제"""
    source_text = state["source_text"]
    current_translation = state["current_translation"]

    system_prompt = """당신은 번역 품질을 검수하는 언어 전문가(Linguistic Reviewer)입니다.
[원문]과 [번역본]을 대조하여 다음 기준에 따라 비평하십시오.
1. Accuracy: 의미 왜곡이나 누락이 있는가?
2. Terminology: 제공된 용어집을 준수했는가?
3. Style: 타겟 독자에게 적합한 톤앤매너인가?
오류 발견 시 심각도(Critical/Major/Minor)를 명시하고, 구체적인 수정 방향을 제시하십시오.
번역이 완벽하다면 is_pass를 true로 설정하십시오."""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"원문:\n{source_text}\n\n번역본:\n{current_translation}"),
    ]

    structured_model = critic_model.with_structured_output(CriticReport)
    report: CriticReport = structured_model.invoke(messages)

    # 구조화된 리포트를 문자열로도 저장 (refine_node에서 사용)
    report_text = f"PASS: {report.is_pass}\n요약: {report.summary}"
    if report.errors:
        report_text += "\n\n발견된 오류:"
        for err in report.errors:
            report_text += f"\n- [{err.severity}] {err.category}: {err.location} → {err.suggestion}"

    return {
        "critic_report": report_text,
        "is_satisfactory": report.is_pass,
    }


def refine_node(state: TranslationState):
    """번역본 수정 에이전트 — 구조화된 에러를 심각도별 정렬하여 반영"""
    current_translation = state["current_translation"]
    critic_report = state["critic_report"]
    loop_count = state["loop_count"]

    system_prompt = """당신은 전문번역 에디터입니다.
[Critic Agent의 비평 리포트]를 완벽하게 반영하여 번역본을 수정하십시오.
Critical → Major → Minor 순으로 우선 처리하십시오.
당신의 목표는 비평에서 지적된 모든 오류를 해결하는 동시에,
전체 문장의 유창성을 해치지 않는 것입니다.
수정된 번역문만 출력하십시오."""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"이전 번역본:\n{current_translation}\n\n비평 리포트:\n{critic_report}"),
    ]

    response = base_model.invoke(messages)
    refined_translation = response.content

    return {
        "current_translation": refined_translation,
        "loop_count": loop_count + 1,
    }


def evaluate_node(state: TranslationState):
    """최종 평가 에이전트 — Structured Output으로 정량 판정"""
    source_text = state["source_text"]
    first_translation = state["first_translation"]
    final_translation = state["current_translation"]

    system_prompt = """당신은 번역 시스템 성능 분석가입니다.
제공된 [최종 번역본]을 [원문] 및 [초안]과 대조하여 평가하십시오.
- scores: faithfulness, fluency, terminology, style 각각 1~5점
- refinement_gain: 초안 대비 최종본의 개선도 (High/Medium/Low)
- reload_confirmed: 모든 점수가 4점 이상이고 개선도가 High인 경우에만 true
- analyst_comment: 수정 과정에서 어떤 핵심적 개선이 있었는지 기술"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"원문:\n{source_text}\n\n초안:\n{first_translation}\n\n최종본:\n{final_translation}"),
    ]

    structured_model = evaluation_model.with_structured_output(EvaluationReport)
    report: EvaluationReport = structured_model.invoke(messages)

    return {
        "evaluation_report": {
            "scores": report.scores.model_dump(),
            "refinement_gain": report.refinement_gain,
            "reload_confirmed": report.reload_confirmed,
            "analyst_comment": report.analyst_comment,
        },
        "reload_confirmed": report.reload_confirmed,
    }


def feedback_node(state: TranslationState):
    """피드백 재적재 노드 — 확정된 번역을 GCS에 저장하고 재색인 트리거"""
    return reload_feedback(state)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

def should_refine(state: TranslationState):
    """수정 여부 결정 라우터 — 최대 3회 루프"""
    if state["is_satisfactory"] or state["loop_count"] >= 3:
        return "evaluate"
    return "refine"


def should_reload(state: TranslationState):
    """피드백 재적재 여부 결정 라우터"""
    if state.get("reload_confirmed", False):
        return "feedback"
    return "end"


# ---------------------------------------------------------------------------
# Graph Construction
# ---------------------------------------------------------------------------

workflow = StateGraph(TranslationState)

# 노드 등록
workflow.add_node("translate", translate_node)
workflow.add_node("critic", critic_node)
workflow.add_node("refine", refine_node)
workflow.add_node("evaluate", evaluate_node)
workflow.add_node("feedback", feedback_node)

# 엔트리 포인트
workflow.set_entry_point("translate")

# 엣지
workflow.add_edge("translate", "critic")

workflow.add_conditional_edges(
    "critic",
    should_refine,
    {
        "evaluate": "evaluate",
        "refine": "refine",
    },
)

workflow.add_edge("refine", "critic")

workflow.add_conditional_edges(
    "evaluate",
    should_reload,
    {
        "feedback": "feedback",
        "end": END,
    },
)

workflow.add_edge("feedback", END)

# 컴파일 (langgraph dev 환경에서는 플랫폼이 체크포인터를 자동 관리)
app = workflow.compile()
