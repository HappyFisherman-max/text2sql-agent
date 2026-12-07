"""LLM-as-judge：评结果解读质量。

Text-to-SQL 的评测分层：
- SQL 对错 → Execution Accuracy（确定性，execution_accuracy.py）
- 解读质量 → LLM-as-judge（主观，用 LLM 按 rubric 打分）

为什么只评解读不评对错：SQL 对错是确定性的（执行结果比对），
不该用 LLM 主观判断；而解读（interpret_agent 的自然语言输出）
是主观的，才需要 LLM 按 rubric 打分。

设计上缓解 LLM-as-judge 的两个经典偏差：
- 长度偏差（judge 偏爱长答案）→ rubric 里明确「简洁性」维度
- 位置偏差（judge 偏爱靠前的）→ temperature=0 保证确定性输出
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from resilience.llm_router import router  # noqa: E402

JUDGE_PROMPT = """你是评测裁判，评一段数据查询解读的质量。

按以下四个维度打分（每项 0-5 分）：
- correctness（正确性）：解读是否准确反映查询结果，有没有编造数字
- completeness（完整性）：是否覆盖了查询结果里的关键信息
- conciseness（简洁性）：是否简洁、无冗余废话
- chart_choice（图表选择）：图表类型（bar/line/pie/table）是否适合这个数据

输出必须是 JSON：
{"correctness": 5, "completeness": 5, "conciseness": 5, "chart_choice": 5}
"""

MAX_TOTAL = 20  # 4 维度 × 5 分


def judge_interpretation(question: str, sql: str, columns: list, rows: list,
                         answer: str, chart_type: str) -> dict:
    """评一段解读，返回 {scores, total, max_total}。"""
    resp = router.chat(
        messages=[
            {"role": "system", "content": JUDGE_PROMPT},
            {
                "role": "user",
                "content": (
                    f"问题：{question}\n"
                    f"SQL：{sql}\n"
                    f"结果列：{columns}\n"
                    f"结果数据：{rows}\n"
                    f"解读：{answer}\n"
                    f"图表类型：{chart_type}"
                ),
            },
        ],
        complexity="simple",
        response_format={"type": "json_object"},
        temperature=0.0,
    )
    try:
        scores = json.loads(resp.choices[0].message.content or "{}")
    except json.JSONDecodeError:
        scores = {}

    return {
        "scores": scores,
        "total": sum(scores.values()),
        "max_total": MAX_TOTAL,
    }


def judge_result(result: dict, question: str) -> dict:
    """评 run_agent 的返回结果里的解读。"""
    return judge_interpretation(
        question,
        result.get("sql", ""),
        result.get("columns", []),
        result.get("rows", []),
        result.get("answer", ""),
        result.get("chart_type", "table"),
    )


if __name__ == "__main__":
    # 演示：跑一次查询，然后用 LLM-as-judge 评解读质量
    from agent.agent import run_agent

    q = "各品类销售额是多少？"
    result = run_agent(q)
    if "error" in result:
        print(f"查询失败：{result['error']}")
        sys.exit(1)

    verdict = judge_result(result, q)
    print(f"问题：{q}")
    print(f"解读：{result['answer']}")
    print(f"\nLLM-as-judge 评分：{verdict['scores']}")
    print(f"总分：{verdict['total']}/{verdict['max_total']}")
