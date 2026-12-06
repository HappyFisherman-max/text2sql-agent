"""SQL 执行工具：安全拦截 + 只读约束 + 行数上限。

Text-to-SQL 直接操作数据库，安全是第一道防线：
- 只允许 SELECT（写操作一律拒绝）
- 拦截危险关键词（DROP/DELETE/...），防止 LLM 被话术诱导生成破坏性 SQL
- 结果行数上限，防止全表扫描拖垮服务
"""
import re
import sqlite3

MAX_ROWS = 100

# 危险操作关键词（任何位置出现都拦截，含子查询）
_DANGEROUS = ("DROP", "DELETE", "TRUNCATE", "INSERT", "UPDATE", "ALTER", "CREATE", "REPLACE")


def check_sql_safety(sql: str) -> str | None:
    """检查 SQL 是否安全（只读 SELECT）。安全返回 None，否则返回错误信息。"""
    stripped = sql.strip().rstrip(";").strip()
    upper = stripped.upper()

    if not upper.startswith("SELECT"):
        return f"只允许 SELECT 查询，收到：{stripped[:60]}"

    for kw in _DANGEROUS:
        if re.search(rf"\b{kw}\b", upper):
            return f"检测到危险操作 {kw}，已拦截"

    return None


def execute_sql(sql: str, db_path: str) -> dict:
    """执行只读 SQL，返回 {ok, columns, rows, error}。"""
    err = check_sql_safety(sql)
    if err:
        return {"ok": False, "error": err}

    try:
        conn = sqlite3.connect(db_path)
        conn.text_factory = str  # 结果统一按 str 返回，保证可 JSON 序列化
        cursor = conn.cursor()
        cursor.execute(sql)
        columns = [d[0] for d in cursor.description] if cursor.description else []
        rows = [list(row) for row in cursor.fetchmany(MAX_ROWS)]
        conn.close()
        return {"ok": True, "columns": columns, "rows": rows}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
