"""Agent 编排器：把多 Agent 串成 Text-to-SQL 完整流程。

流程：
1. Schema Linking：双路检索（Qdrant 语义 + Neo4j 结构）定位相关表和 JOIN 路径
2. 规划 agent：复杂问题拆成子问题
3. 对每个子问题：
   - SQL 生成 agent → SQL
   - SQL 审查 agent → 审查（不安全/错误则反馈重写）
   - execute_sql 执行 → 报错则反思重写
4. 结果解读 agent：自然语言 + 图表类型

这是 Text-to-SQL 最核心的「生成 → 审查 → 执行 → 反思」闭环。
"""
import config
from agent.agents import generate_sql, plan_agent, review_agent, interpret_agent, summarize_agent, hyde_agent, route_agent
from schema_linking import linker, few_shot
from schema_linking.schema import parse_schema
from tools.execute_sql import execute_sql

MAX_REFLECT = 3  # 单个子问题的最大重写次数（审查不通过 + 执行报错合计）
MAX_HISTORY = 5  # 多轮对话上下文窗口：只保留最近 N 轮历史


def _format_history(history: list, max_turns: int = MAX_HISTORY) -> str:
    """上下文管理：最近 N 轮完整 + 更早的历史压缩成摘要。

    「滑动窗口 + 摘要」混合策略（对比纯截断）：
    - 纯截断：直接丢弃旧历史，简单但丢信息（第 6 轮就忘了第 1 轮在查什么）
    - 摘要压缩：把旧历史用 LLM 压缩成摘要，保留"用户关心什么"的语义，
      代价是多一次 LLM 调用（用 token 换信息保留）
    """
    if not history:
        return ""
    recent = history[-max_turns:]   # 最近 N 轮：保留完整（问题 + SQL），保证追问精确
    old = history[:-max_turns]      # 更早的：压缩成摘要

    lines = []
    if old:
        text = "\n".join(f"- {t['question']}（SQL: {t['sql']}）" for t in old)
        summary = summarize_agent(text)
        if summary:
            lines.append(f"【历史摘要】{summary}")
    lines.append("【最近对话】")
    for turn in recent:
        lines.append(f"- 问题：{turn['question']}；SQL：{turn['sql']}")
    return "\n".join(lines)


def _solve_sub_question(question: str, schema_prompt: str, db_path: str, complexity: str = "complex") -> dict:
    """解决一个子问题：生成 → 审查 → 执行 → 反思。"""
    feedback = ""
    for _ in range(MAX_REFLECT + 1):
        prompt = schema_prompt + (f"\n\n反馈：{feedback}" if feedback else "")
        gen = generate_sql(question, prompt, complexity=complexity)
        sql = gen.get("sql", "").strip()

        if not sql:
            feedback = "未生成有效 SQL，请重新生成"
            continue

        review = review_agent(question, sql, schema_prompt)
        if not review["ok"]:
            feedback = "审查不通过：" + "；".join(review["issues"])
            continue

        result = execute_sql(sql, db_path)
        if result["ok"]:
            return {
                "question": question,
                "sql": sql,
                "columns": result["columns"],
                "rows": result["rows"],
            }

        feedback = f"SQL 执行报错：{result['error']}"

    return {"question": question, "sql": "", "columns": [], "rows": [], "error": feedback}


def run_agent(question: str, db_path: str | None = None, history: list | None = None) -> dict:
    """同步版：编排整个 Text-to-SQL 流程，支持多轮对话。

    history: 之前的对话历史 [{question, sql, answer}]，追问时传入，
    让 LLM 理解「按月份呢」是延续上一轮的查询。
    """
    history = list(history or [])
    db_path = db_path or config.DB_PATH
    schema = parse_schema(db_path, sample_values=True)

    # 查询路由：判断简单/复杂，简单问题省去 plan 拆解
    complexity = route_agent(question)

    # HyDE：生成假设的 schema 描述，弥合「口语问题」和「字段名」的语义鸿沟
    hyde_desc = hyde_agent(question)

    linked = linker.link_schema(hyde_desc, schema)
    schema_prompt = linker.format_schema_prompt(
        schema, linked["tables"], linked["join_paths"]
    )

    # 上下文管理：把对话历史附加到 prompt，让规划/生成 agent 都能看到历史
    ctx = _format_history(history)
    if ctx:
        schema_prompt += "\n\n" + ctx

    # few-shot：检索相似 Q-SQL 示例，让 LLM 学习查询模式
    few_shot_prompt = few_shot.format_examples(few_shot.search_examples(question))
    if few_shot_prompt:
        schema_prompt += "\n\n" + few_shot_prompt

    # 按复杂度分发：简单直接生成，复杂走 plan 拆解
    sub_questions = [question] if complexity == "simple" else plan_agent(question, schema_prompt)
    solutions = [_solve_sub_question(sq, schema_prompt, db_path, complexity) for sq in sub_questions]

    if solutions and all("error" in s for s in solutions):
        return {"error": "；".join(s["error"] for s in solutions)}

    primary = solutions[0]
    if "error" in primary:
        return {"error": primary["error"]}

    interpretation = interpret_agent(
        question, primary["sql"], primary["columns"], primary["rows"]
    )

    # 把本轮追加进历史，供下一轮追问使用
    new_history = history + [{
        "question": question,
        "sql": primary["sql"],
        "answer": interpretation["answer"],
    }]

    return {
        "sql": primary["sql"],
        "columns": primary["columns"],
        "rows": primary["rows"],
        "tables": linked["tables"],
        "sub_questions": sub_questions,
        "solutions": solutions,
        "answer": interpretation["answer"],
        "chart_type": interpretation["chart_type"],
        "history": new_history,
    }


def run_agent_stream(question: str, db_path: str | None = None, history: list | None = None):
    """流式版：yield 关键事件，供 SSE 逐条推送。

    事件类型：
    - schema      {"type","tables","degraded"}      Schema Linking 结果
    - plan        {"type","sub_questions"}          规划拆解
    - sql         {"type","sql","attempt"}          生成的 SQL（可能多次）
    - sql_error   {"type","error"}                  执行报错（触发反思）
    - result      {"type","columns","rows"}         执行成功结果
    - answer      {"type","answer","chart_type"}    解读 + 图表类型
    - error       {"type","error"}                  整体失败
    - done        {"type","sql","tables"}           结束
    """
    history = list(history or [])
    db_path = db_path or config.DB_PATH
    schema = parse_schema(db_path, sample_values=True)

    complexity = route_agent(question)
    hyde_desc = hyde_agent(question)
    linked = linker.link_schema(hyde_desc, schema)
    schema_prompt = linker.format_schema_prompt(
        schema, linked["tables"], linked["join_paths"]
    )
    ctx = _format_history(history)
    if ctx:
        schema_prompt += "\n\n" + ctx
    few_shot_prompt = few_shot.format_examples(few_shot.search_examples(question))
    if few_shot_prompt:
        schema_prompt += "\n\n" + few_shot_prompt
    yield {"type": "schema", "tables": linked["tables"], "degraded": linked["degraded"]}

    sub_questions = [question] if complexity == "simple" else plan_agent(question, schema_prompt)
    yield {"type": "plan", "sub_questions": sub_questions}

    primary = None
    last_feedback = ""
    for sq in sub_questions:
        feedback = ""
        for attempt in range(MAX_REFLECT + 1):
            prompt = schema_prompt + (f"\n\n反馈：{feedback}" if feedback else "")
            gen = generate_sql(sq, prompt, complexity=complexity)
            sql = gen.get("sql", "").strip()

            if not sql:
                feedback = "未生成有效 SQL"
                continue

            review = review_agent(sq, sql, schema_prompt)
            if not review["ok"]:
                feedback = "审查不通过：" + "；".join(review["issues"])
                continue

            yield {"type": "sql", "sql": sql, "attempt": attempt + 1}

            result = execute_sql(sql, db_path)
            if result["ok"]:
                primary = {"sql": sql, "columns": result["columns"], "rows": result["rows"]}
                yield {"type": "result", "columns": result["columns"], "rows": result["rows"]}
                break

            feedback = f"SQL 执行报错：{result['error']}"
            last_feedback = feedback
            yield {"type": "sql_error", "error": result["error"]}

        if primary:
            break

    if not primary:
        yield {"type": "error", "error": last_feedback or "所有子问题解决失败"}
        return

    interpretation = interpret_agent(
        question, primary["sql"], primary["columns"], primary["rows"]
    )
    yield {
        "type": "answer",
        "answer": interpretation["answer"],
        "chart_type": interpretation["chart_type"],
    }
    new_history = history + [{
        "question": question,
        "sql": primary["sql"],
        "answer": interpretation["answer"],
    }]
    yield {
        "type": "done",
        "sql": primary["sql"],
        "tables": linked["tables"],
        "history": new_history,
    }
