"""Spider 数据集的加载与 schema 格式化。

Spider（耶鲁大学）是 Text-to-SQL 的经典 benchmark：
- dev.json：问题 + 标准答案 SQL（每条约 {db_id, question, query}）
- tables.json：每个数据库的表结构（表名/列名/类型/主键/外键）
- database/<db_id>/<db_id>.sqlite：数据库文件
"""
import json
from pathlib import Path


def load_dev(dev_path: str) -> list:
    with open(dev_path, encoding="utf-8") as f:
        return json.load(f)


def load_tables(tables_path: str) -> list:
    with open(tables_path, encoding="utf-8") as f:
        return json.load(f)


def format_schema_from_tables(db_entry: dict) -> str:
    """从 Spider tables.json 的一个 db 条目生成给 LLM 的 schema prompt。

    Spider 数据结构：
    - table_names_original: 表名列表
    - column_names_original: [[table_idx, col_name], ...]，首个是 [-1, "*"] 占位
    - column_types: 每个列的类型（与 column_names 对齐）
    - foreign_keys: [[from_col_idx, to_col_idx], ...]，idx 是列在 column_names 中的位置
    """
    tables = db_entry["table_names_original"]
    columns = db_entry["column_names_original"]
    types = db_entry["column_types"]
    foreign_keys = db_entry.get("foreign_keys", [])

    # 按表组织列（跳过 idx=0 的 "*" 占位）
    table_columns = {t: [] for t in tables}
    for idx in range(1, len(columns)):
        t_idx, col_name = columns[idx]
        if t_idx == -1:
            continue
        table_columns[tables[t_idx]].append({"name": col_name, "type": types[idx]})

    lines = []
    for table in tables:
        cols = ", ".join(f"{c['name']} {c['type']}" for c in table_columns[table])
        lines.append(f"表 {table}({cols})")

    if foreign_keys:
        lines.append("表间关系（JOIN 条件）：")
        for from_idx, to_idx in foreign_keys:
            from_t, from_col = columns[from_idx]
            to_t, to_col = columns[to_idx]
            if from_t == -1 or to_t == -1:
                continue
            lines.append(f"  {tables[from_t]}.{from_col} = {tables[to_t]}.{to_col}")

    return "\n".join(lines)


def db_path_of(spider_dir: Path, db_id: str) -> str:
    """返回 Spider 数据库文件的路径。"""
    return str(spider_dir / "database" / db_id / f"{db_id}.sqlite")
