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
from agent.agents import generate_sql, plan_agent, review_agent, interpret_agent
from schema_linking import linker
from schema_linking.schema import parse_schema
from tools.execute_sql import execute_sql

MAX_REFLECT = 3  # 单个子问题的最大重写次数（审查不通过 + 执行报错合计）


def _solve_sub_question(question: str, schema_prompt: str, db_path: str) -> dict:
    """解决一个子问题：生成 → 审查 → 执行 → 反思。"""
    feedback = ""
    for _ in range(MAX_REFLECT + 1):
        prompt = schema_prompt + (f"\n\n反馈：{feedback}" if feedback else "")
        gen = generate_sql(question, prompt)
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


def run_agent(question: str, db_path: str | None = None) -> dict:
    """同步版：编排整个 Text-to-SQL 流程，返回完整结果。"""
    db_path = db_path or config.DB_PATH
    schema = parse_schema(db_path, sample_values=True)

    linked = linker.link_schema(question, schema)
    schema_prompt = linker.format_schema_prompt(
        schema, linked["tables"], linked["join_paths"]
    )

    sub_questions = plan_agent(question, schema_prompt)
    solutions = [_solve_sub_question(sq, schema_prompt, db_path) for sq in sub_questions]

    if solutions and all("error" in s for s in solutions):
        return {"error": "；".join(s["error"] for s in solutions)}

    primary = solutions[0]
    if "error" in primary:
        return {"error": primary["error"]}

    interpretation = interpret_agent(
        question, primary["sql"], primary["columns"], primary["rows"]
    )

    return {
        "sql": primary["sql"],
        "columns": primary["columns"],
        "rows": primary["rows"],
        "tables": linked["tables"],
        "sub_questions": sub_questions,
        "solutions": solutions,
        "answer": interpretation["answer"],
        "chart_type": interpretation["chart_type"],
    }


def run_agent_stream(question: str, db_path: str | None = None):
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
    db_path = db_path or config.DB_PATH
    schema = parse_schema(db_path, sample_values=True)

    linked = linker.link_schema(question, schema)
    schema_prompt = linker.format_schema_prompt(
        schema, linked["tables"], linked["join_paths"]
    )
    yield {"type": "schema", "tables": linked["tables"], "degraded": linked["degraded"]}

    sub_questions = plan_agent(question, schema_prompt)
    yield {"type": "plan", "sub_questions": sub_questions}

    primary = None
    last_feedback = ""
    for sq in sub_questions:
        feedback = ""
        for attempt in range(MAX_REFLECT + 1):
            prompt = schema_prompt + (f"\n\n反馈：{feedback}" if feedback else "")
            gen = generate_sql(sq, prompt)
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
    yield {"type": "done", "sql": primary["sql"], "tables": linked["tables"]}
