"""多 Agent 角色：规划 / SQL 生成 / SQL 审查 / 结果解读。

每个 agent 是一个独立的 LLM 调用，用不同的 system prompt 定义职责边界。
通过 @observe 装饰，Langfuse 能分别追踪每个角色的调用。
"""
import json
import re

from langfuse.decorators import observe

from agent.prompts import SYSTEM_PROMPT, PLAN_PROMPT, REVIEW_PROMPT, INTERPRET_PROMPT, SUMMARIZE_PROMPT, HYDE_PROMPT, ROUTE_PROMPT
from resilience.llm_router import router


def _parse_json(content: str) -> dict:
    """解析 LLM 输出的 JSON，失败返回空 dict。"""
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {}


@observe()
def generate_sql(question: str, schema_prompt: str, temperature: float = 0.0, complexity: str = "complex") -> dict:
    """SQL 生成 agent：基于候选 schema 生成 SQL（结构化输出）。

    temperature 默认 0（贪婪采样）——SQL 是精确任务，需要确定性输出，
    评测和实际应用都用 T=0 保证结果可复现、准确。
    complexity 由查询路由（route_agent）决定：复杂查询用强模型、简单查询用便宜模型。
    """
    resp = router.chat(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"数据库表结构：\n{schema_prompt}\n\n"
                    f"问题：{question}\n\n请生成 SQL，输出 JSON。"
                ),
            },
        ],
        complexity=complexity,
        response_format={"type": "json_object"},
        temperature=temperature,
    )
    content = resp.choices[0].message.content or ""
    data = _parse_json(content)
    if "sql" not in data:
        # 兜底：正则提取 sql
        m = re.search(r'"sql"\s*:\s*"(.+?)"', content, re.DOTALL)
        data["sql"] = m.group(1) if m else ""
    return data


@observe()
def plan_agent(question: str, schema_prompt: str) -> list:
    """规划 agent：拆解复杂问题，返回子问题列表。"""
    resp = router.chat(
        messages=[
            {"role": "system", "content": PLAN_PROMPT},
            {"role": "user", "content": f"表结构：\n{schema_prompt}\n\n问题：{question}"},
        ],
        complexity="complex",
        response_format={"type": "json_object"},
    )
    data = _parse_json(resp.choices[0].message.content or "")
    subs = data.get("sub_questions", [])
    return subs if subs else [question]


@observe()
def review_agent(question: str, sql: str, schema_prompt: str) -> dict:
    """SQL 审查 agent：检查安全和正确性，返回 {ok, issues}。"""
    resp = router.chat(
        messages=[
            {"role": "system", "content": REVIEW_PROMPT},
            {
                "role": "user",
                "content": f"表结构：\n{schema_prompt}\n\n问题：{question}\nSQL：{sql}",
            },
        ],
        complexity="complex",
        response_format={"type": "json_object"},
    )
    data = _parse_json(resp.choices[0].message.content or "")
    return {
        "ok": bool(data.get("ok", True)),
        "issues": data.get("issues", []),
    }


@observe()
def interpret_agent(question: str, sql: str, columns: list, rows: list) -> dict:
    """结果解读 agent：自然语言 + 图表类型，返回 {answer, chart_type}。"""
    resp = router.chat(
        messages=[
            {"role": "system", "content": INTERPRET_PROMPT},
            {
                "role": "user",
                "content": (
                    f"问题：{question}\nSQL：{sql}\n"
                    f"结果列：{columns}\n结果数据：{rows}"
                ),
            },
        ],
        complexity="simple",
        response_format={"type": "json_object"},
    )
    data = _parse_json(resp.choices[0].message.content or "")
    answer = data.get("answer", "")
    if not answer:  # 兜底：解析失败时用原始文本
        answer = resp.choices[0].message.content or ""
    return {
        "answer": answer,
        "chart_type": data.get("chart_type", "table"),
    }


@observe()
def summarize_agent(history_text: str) -> str:
    """历史摘要 agent：把较早的对话历史压缩成摘要（上下文压缩）。"""
    resp = router.chat(
        messages=[
            {"role": "system", "content": SUMMARIZE_PROMPT},
            {"role": "user", "content": history_text},
        ],
        complexity="simple",
        temperature=0.0,
    )
    return resp.choices[0].message.content or ""


@observe()
def hyde_agent(question: str) -> str:
    """HyDE agent：生成假设的 schema 描述，弥合「口语问题」和「字段名」的语义鸿沟。"""
    resp = router.chat(
        messages=[
            {"role": "system", "content": HYDE_PROMPT},
            {"role": "user", "content": question},
        ],
        complexity="simple",
        temperature=0.0,
    )
    return resp.choices[0].message.content or question  # 失败回退到原始问题


@observe()
def route_agent(question: str) -> str:
    """查询路由 agent：判断问题是简单还是复杂，返回 "simple" / "complex"。"""
    resp = router.chat(
        messages=[
            {"role": "system", "content": ROUTE_PROMPT},
            {"role": "user", "content": question},
        ],
        complexity="simple",
        response_format={"type": "json_object"},
        temperature=0.0,
    )
    data = _parse_json(resp.choices[0].message.content or "")
    return data.get("complexity", "complex")  # 默认走复杂流程，保证准确率
