import os
from typing import TypedDict, Annotated, List, Optional
from dotenv import load_dotenv

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END

# .env 파일 로드
load_dotenv()

# 상태 정의
class TranslationState(TypedDict):
    source_text: str
    current_translation: str
    first_translation: str
    critic_report: str
    loop_count: int
    is_satisfactory: bool
    evaluation_report: dict
    reload_confirmed: bool

# 모델 설정
# PRD에서 언급된 Claude 3.5 Sonnet 사용
model = ChatAnthropic(model="claude-3-5-sonnet-20240620")

# --- Nodes ---

def translate_node(state: TranslationState):
    """1차 번역본 생성 에이전트"""
    source_text = state["source_text"]
    
    system_prompt = """당신은 도메인 특화 지식을 갖춘 전문 번역가입니다. 
제공된 [RAG Context]의 유사 번역 사례와 [Glossary]를 엄격히 준수하여 원문을 번역하십시오.
단순한 직역보다 해당 산업군에서 실제로 사용하는 자연스러운 표현을 우선시하며, 
과거 피드백 이력이 있다면 해당 수정 사항을 이번 번역에 즉각 반영하십시오."""
    
    # 실제 구현에서는 여기서 Vector DB 검색 결과가 포함되어야 함
    # 현재는 기본 번역 수행
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"다음 원문을 번역하십시오:\n\n{source_text}")
    ]
    
    response = model.invoke(messages)
    translation = response.content
    
    return {
        "current_translation": translation,
        "first_translation": translation,
        "loop_count": 0
    }

def critic_node(state: TranslationState):
    """번역 품질 비평 에이전트"""
    source_text = state["source_text"]
    current_translation = state["current_translation"]
    
    system_prompt = """당신은 번역 품질을 검수하는 언어 전문가(Linguistic Reviewer)입니다. 
[원문]과 [1차 번역본]을 대조하여 다음 기준에 따라 비평하십시오.
1. Accuracy: 의미 왜곡이나 누락이 있는가?
2. Terminology: 제공된 용어집을 준수했는가?
3. Style: 타겟 독자에게 적합한 톤앤매너인가?
오류 발견 시 심각도(Critical/Major/Minor)를 명시하고, 구체적인 수정 방향을 제시하십시오.

만약 번역이 완벽하다면 'PASS'라고 명시하십시오."""
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"원문:\n{source_text}\n\n번역본:\n{current_translation}")
    ]
    
    response = model.invoke(messages)
    report = response.content
    
    is_satisfactory = "PASS" in report.upper()
    
    return {
        "critic_report": report,
        "is_satisfactory": is_satisfactory
    }

def refine_node(state: TranslationState):
    """번역본 수정 에이전트"""
    current_translation = state["current_translation"]
    critic_report = state["critic_report"]
    loop_count = state["loop_count"]
    
    system_prompt = """당신은 전문번역 에디터입니다. 
[Critic Agent의 비평 리포트]를 완벽하게 반영하여 번역본을 수정하십시오.
당신의 목표는 비평에서 지적된 모든 오류를 해결하는 동시에, 
전체 문장의 유창성을 해치지 않는 것입니다. 
지적되지 않은 부분이라도 더 나은 표현이 있다면 개선하되, 원문의 의미를 훼손하지 마십시오."""
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"이전 번역본:\n{current_translation}\n\n비평 리포트:\n{critic_report}")
    ]
    
    response = model.invoke(messages)
    refined_translation = response.content
    
    return {
        "current_translation": refined_translation,
        "loop_count": loop_count + 1
    }

def evaluate_node(state: TranslationState):
    """최종 평가 에이전트"""
    source_text = state["source_text"]
    first_translation = state["first_translation"]
    final_translation = state["current_translation"]
    
    system_prompt = """당신은 번역 시스템 성능 분석가입니다. 
제공된 [최종 번역본]을 [원문] 및 [기준 번역]과 대조하여 다음 JSON 형식으로 평가하십시오.
- scores: {faithfulness: int, fluency: int, terminology: int, style: int}
- refinement_gain: "High" | "Medium" | "Low"
- reload_confirmed: boolean (모든 점수가 4점 이상이고 개선도가 High인 경우에만 true)
- analyst_comment: "수정 과정에서 어떤 핵심적 개선이 있었는지 기술"
JSON 형식으로만 응답하십시오."""
    
    # 실제 Ground Truth가 없는 경우를 대비해 Self-Evaluation 수행
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"원문: {source_text}\n초안: {first_translation}\n최종본: {final_translation}")
    ]
    
    response = model.invoke(messages)
    # JSON 파싱 로직은 실제 환경에서 추가 필요 (여기서는 문자열로 저장)
    
    return {
        "evaluation_report": {"raw": response.content},
        "reload_confirmed": "true" in response.content.lower()
    }

# --- Router ---

def should_refine(state: TranslationState):
    """수정 여부 결정 라우터"""
    if state["is_satisfactory"] or state["loop_count"] >= 3:
        return "evaluate"
    return "refine"

# --- Graph Construction ---

workflow = StateGraph(TranslationState)

workflow.add_node("translate", translate_node)
workflow.add_node("critic", critic_node)
workflow.add_node("refine", refine_node)
workflow.add_node("evaluate", evaluate_node)

workflow.set_entry_point("translate")
workflow.add_edge("translate", "critic")

workflow.add_conditional_edges(
    "critic",
    should_refine,
    {
        "evaluate": "evaluate",
        "refine": "refine"
    }
)

workflow.add_edge("refine", "critic")
workflow.add_edge("evaluate", END)

# 앱 컴파일
app = workflow.compile()
