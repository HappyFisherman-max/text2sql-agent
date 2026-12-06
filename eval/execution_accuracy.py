"""执行准确率（Execution Accuracy）：Text-to-SQL 的核心指标。

两个 SQL（生成的 + 标准答案）分别执行，比较结果集是否一致。
这是确定性评测——对就是对、错就是错，不靠 LLM 主观打分。
"""
import sqlite3


def _run_sql(db_path: str, sql: str) -> dict:
    """直接执行 SQL（评测用，不经过安全拦截，因为都是只读查询）。"""
    try:
        conn = sqlite3.connect(db_path)
        conn.text_factory = str  # 统一按 str 返回，结果比较更稳健
        cur = conn.cursor()
        cur.execute(sql)
        columns = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall()
        conn.close()
        return {"ok": True, "columns": columns, "rows": rows}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


def compare_results(r1: dict, r2: dict) -> bool:
    """比较两个执行结果是否一致（忽略行顺序，set 比较）。"""
    if not r1["ok"] or not r2["ok"]:
        return False
    return set(tuple(r) for r in r1["rows"]) == set(tuple(r) for r in r2["rows"])


def execution_accuracy(generated_sql: str, gold_sql: str, db_path: str) -> bool:
    """生成 SQL 与标准答案 SQL 的执行结果是否一致。"""
    return compare_results(_run_sql(db_path, generated_sql), _run_sql(db_path, gold_sql))
