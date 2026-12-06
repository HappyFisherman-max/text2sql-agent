"""解析 SQLite 数据库的 schema（表、字段、主键、外键）。

Schema Linking 的第一步：把数据库的「元数据」结构化，供后续
embedding（语义检索）和 Neo4j 建图（结构检索）使用。
"""
import sqlite3


def parse_schema(db_path: str, sample_values: bool = False, value_limit: int = 5) -> dict:
    """解析 SQLite schema，可选采样字符串字段的 distinct 值（值链接）。

    返回:
        {
            "table_name": {
                "columns": [{"name": str, "type": str, "values": [...]?}, ...],
                "primary_keys": [str, ...],
                "foreign_keys": [{"column": str, "ref_table": str, "ref_column": str}, ...],
            }
        }

    sample_values=True 时，对 TEXT/CHAR 字段采样 distinct 值存入 columns[i]["values"]，
    用于解决「值幻觉」——LLM 只看 schema 看不到实际数据值，会把"数码"猜成"数码产品"。
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    )
    tables = [row[0] for row in cursor.fetchall()]

    schema = {}
    for table in tables:
        # PRAGMA table_info 返回列：(cid, name, type, notnull, dflt_value, pk)
        cursor.execute(f'PRAGMA table_info("{table}")')
        infos = cursor.fetchall()
        columns = [
            {"name": info[1], "type": info[2] or ""}
            for info in infos
        ]
        primary_keys = [info[1] for info in infos if info[5] > 0]

        # 采样字符串字段的 distinct 值（值链接）
        if sample_values:
            for col in columns:
                if "TEXT" in col["type"].upper() or "CHAR" in col["type"].upper():
                    cursor.execute(
                        f'SELECT DISTINCT "{col["name"]}" FROM "{table}" '
                        f'WHERE "{col["name"]}" IS NOT NULL LIMIT {value_limit}'
                    )
                    col["values"] = [row[0] for row in cursor.fetchall()]

        # PRAGMA foreign_key_list 返回列：(id, seq, table, from, to, on_update, on_delete, match)
        cursor.execute(f'PRAGMA foreign_key_list("{table}")')
        foreign_keys = [
            {"column": fk[3], "ref_table": fk[2], "ref_column": fk[4]}
            for fk in cursor.fetchall()
        ]

        schema[table] = {
            "columns": columns,
            "primary_keys": primary_keys,
            "foreign_keys": foreign_keys,
        }

    conn.close()
    return schema


def column_text(table: str, column: dict) -> str:
    """字段的语义描述文本，供 embedding 使用。

    例如: "orders.total_amount (number)"，字段名 + 类型自带语义，
    无需人工维护注释（SQLite 本身没有注释字段）。
    """
    dtype = column["type"] or "unknown"
    return f"{table}.{column['name']} ({dtype})"
