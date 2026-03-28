"""
testdata.csv 기반 중국어→한국어 번역 테스트 (10개 샘플)
LangGraph API (http://127.0.0.1:2024) 호출
"""

import json
import time
import requests

BASE_URL = "http://127.0.0.1:2024"

# --- 10개 테스트 케이스 ---
# testdata.csv 컬럼 헤더 + 데이터 기반 중국어 문장
TEST_CASES = [
    # TC-01: 컬럼 헤더 (단순 용어)
    {
        "id": "TC-01",
        "category": "용어 번역",
        "difficulty": "Easy",
        "source": "日期, 新注册用户数, 活跃用户数, 流水收入(元), 付费用户数, 活跃用户ARPU, 付费渗透率, 付费用户ARPPU, 人均在线时长(分钟), 7日回流用户数"
    },
    # TC-02: 단일 지표 설명 (간단 문장)
    {
        "id": "TC-02",
        "category": "지표 정의",
        "difficulty": "Easy",
        "source": "付费渗透率是指在活跃用户中实际进行付费的用户所占的比例，是衡量游戏商业化能力的核心指标。"
    },
    # TC-03: 특정 날짜 데이터 묘사
    {
        "id": "TC-03",
        "category": "데이터 서술",
        "difficulty": "Medium",
        "source": "2023年8月17日是该产品的首日上线日，当天新注册用户数高达2,133,325人，活跃用户数与新注册用户数完全一致，流水收入达到26,451,825元。"
    },
    # TC-04: 추세 분석 (복합 문장)
    {
        "id": "TC-04",
        "category": "추세 분석",
        "difficulty": "Medium",
        "source": "从2023年8月至10月的数据来看，新注册用户数呈现明显的下降趋势，从首日的超200万逐步回落至每日1万左右，但活跃用户数维持在30万以上的水平，说明用户留存表现较为稳健。"
    },
    # TC-05: ARPU/ARPPU 비교 분석
    {
        "id": "TC-05",
        "category": "KPI 분석",
        "difficulty": "Medium",
        "source": "活跃用户ARPU与付费用户ARPPU之间存在显著差异。以2024年1月25日为例，活跃用户ARPU为98.04元，而付费用户ARPPU高达529.93元，两者相差约5.4倍，反映出鲸鱼用户对收入的贡献极为集中。"
    },
    # TC-06: 이상치 감지 서술
    {
        "id": "TC-06",
        "category": "이상치 분석",
        "difficulty": "Hard",
        "source": "2023年10月25日出现了异常高的付费渗透率（18.95%），远超日常水平（通常在8-12%之间），同时付费用户数达到56,928人，推测当天可能进行了大型促销活动或限时礼包投放。"
    },
    # TC-07: 주말/주중 패턴 비교
    {
        "id": "TC-07",
        "category": "패턴 분석",
        "difficulty": "Hard",
        "source": "通过对比工作日与周末的人均在线时长数据发现，周末的人均在线时长并未显著高于工作日，这与传统认知有所不同。可能的原因是该产品的核心用户群体以上班族为主，碎片化时间利用率较高。"
    },
    # TC-08: 7일 회류 사용자 분석
    {
        "id": "TC-08",
        "category": "리텐션 분석",
        "difficulty": "Hard",
        "source": "7日回流用户数在产品上线初期（2023年9月）维持在5,000至20,000人的高位区间，但进入2024年后逐步下降至2,000至4,000人，表明产品的长期吸引力有所减弱，建议通过版本更新和回归活动来刺激老用户回流。"
    },
    # TC-09: 매출 스파이크 인과 분석 (복잡한 다절 문장)
    {
        "id": "TC-09",
        "category": "인과 분석",
        "difficulty": "Hard",
        "source": "2023年9月29日流水收入突破1,841万元，创下历史新高。当天新注册用户数为28,599人，付费用户数达46,729人，付费渗透率为13.39%。结合该时间节点（国庆节前夕）分析，推测是节日预热活动叠加限定角色卡池开放所致，导致付费意愿集中爆发。"
    },
    # TC-10: 종합 보고서 결론 (격식체)
    {
        "id": "TC-10",
        "category": "보고서 결론",
        "difficulty": "Hard",
        "source": "综上所述，该产品在上线后的14个月内经历了典型的生命周期曲线：爆发期（2023年8-9月）→稳定期（2023年10月-2024年3月）→衰退期（2024年4月至今）。当前阶段的核心课题在于如何通过精细化运营提升付费渗透率，同时控制获客成本以维持健康的LTV/CAC比率。建议重点关注以下三个方向：一是优化新手引导流程以提高首日付费转化率；二是设计阶梯式付费体系以拓宽中低付费用户群体；三是建立数据驱动的个性化推荐系统以提升用户生命周期价值。"
    },
]


def run_test(case: dict) -> dict:
    """단일 테스트 케이스 실행"""
    # 스레드 생성
    thread_resp = requests.post(
        f"{BASE_URL}/threads",
        headers={"Content-Type": "application/json"},
        json={},
    )
    thread_id = thread_resp.json()["thread_id"]

    # 번역 실행
    start_time = time.time()
    run_resp = requests.post(
        f"{BASE_URL}/threads/{thread_id}/runs/wait",
        headers={"Content-Type": "application/json"},
        json={
            "assistant_id": "translation",
            "input": {
                "source_text": case["source"],
                "current_translation": "",
                "first_translation": "",
                "critic_report": "",
                "loop_count": 0,
                "is_satisfactory": False,
                "evaluation_report": {},
                "reload_confirmed": False,
                "rag_context": "",
                "feedback_status": "",
            },
        },
        timeout=180,
    )
    elapsed = round(time.time() - start_time, 1)

    result = run_resp.json()
    eval_report = result.get("evaluation_report", {})
    scores = eval_report.get("scores", {})

    return {
        "id": case["id"],
        "category": case["category"],
        "difficulty": case["difficulty"],
        "source": case["source"],
        "translation": result.get("current_translation", "ERROR"),
        "is_satisfactory": result.get("is_satisfactory", False),
        "loop_count": result.get("loop_count", -1),
        "scores": scores,
        "refinement_gain": eval_report.get("refinement_gain", "N/A"),
        "reload_confirmed": result.get("reload_confirmed", False),
        "analyst_comment": eval_report.get("analyst_comment", ""),
        "feedback_status": result.get("feedback_status", ""),
        "elapsed_sec": elapsed,
    }


def main():
    print("=" * 70)
    print("번역 워크플로우 테스트 시작 (10개 케이스, CN→KR)")
    print("=" * 70)

    results = []
    for i, case in enumerate(TEST_CASES):
        print(f"\n[{i+1}/10] {case['id']} ({case['category']}) - {case['difficulty']}...")
        try:
            r = run_test(case)
            results.append(r)
            avg = 0
            if r["scores"]:
                vals = [v for v in r["scores"].values() if isinstance(v, (int, float))]
                avg = round(sum(vals) / len(vals), 1) if vals else 0
            print(f"  ✓ {r['elapsed_sec']}s | loops={r['loop_count']} | avg_score={avg} | reload={r['reload_confirmed']}")
            print(f"  번역: {r['translation'][:100]}...")
        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            results.append({
                "id": case["id"], "category": case["category"],
                "difficulty": case["difficulty"], "source": case["source"],
                "translation": f"ERROR: {e}", "elapsed_sec": 0,
                "scores": {}, "loop_count": -1, "reload_confirmed": False,
                "is_satisfactory": False, "refinement_gain": "N/A",
                "analyst_comment": "", "feedback_status": "",
            })

    # 결과 JSON 저장
    with open("test_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    # 요약 출력
    print("\n" + "=" * 70)
    print("테스트 결과 요약")
    print("=" * 70)
    total_time = sum(r["elapsed_sec"] for r in results)
    pass_count = sum(1 for r in results if r["is_satisfactory"])
    reload_count = sum(1 for r in results if r["reload_confirmed"])
    refine_count = sum(1 for r in results if r["loop_count"] > 0)

    print(f"총 소요 시간: {total_time:.1f}s")
    print(f"Critic PASS: {pass_count}/10")
    print(f"Refine 루프 발생: {refine_count}/10")
    print(f"피드백 저장(reload): {reload_count}/10")

    for r in results:
        s = r["scores"]
        avg = 0
        if s:
            vals = [v for v in s.values() if isinstance(v, (int, float))]
            avg = round(sum(vals) / len(vals), 1) if vals else 0
        status = "PASS" if r["is_satisfactory"] else "REFINE"
        print(f"  {r['id']} [{r['difficulty']:6s}] {status:6s} | avg={avg} | {r['elapsed_sec']}s | {r['category']}")

    print(f"\n결과 저장: test_results.json")


if __name__ == "__main__":
    main()
