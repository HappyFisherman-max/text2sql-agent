"""表结构查询工具：返回某张表的字段、主键、外键。"""
from schema_linking.schema import parse_schema


def get_table_schema(table: str, db_path: str) -> dict:
    """返回某张表的结构。"""
    schema = parse_schema(db_path)
    if table not in schema:
        return {"ok": False, "error": f"表 {table} 不存在"}
    info = schema[table]
    return {
        "ok": True,
        "table": table,
        "columns": info["columns"],
        "primary_keys": info["primary_keys"],
        "foreign_keys": info["foreign_keys"],
    }
