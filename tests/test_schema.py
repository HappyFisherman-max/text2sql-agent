"""Schema 解析与格式化的纯逻辑测试（不依赖外部服务）。"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from schema_linking.schema import parse_schema, column_text  # noqa: E402
from schema_linking.linker import format_schema_prompt  # noqa: E402


def test_parse_schema_columns_and_keys(tmp_path):
    """解析临时 SQLite，验证表、字段、主键、外键正确读出。"""
    db = tmp_path / "test.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
    conn.execute(
        "CREATE TABLE posts (id INTEGER PRIMARY KEY, user_id INTEGER, "
        "FOREIGN KEY (user_id) REFERENCES users(id))"
    )
    conn.commit()
    conn.close()

    schema = parse_schema(str(db))
    assert set(schema.keys()) == {"users", "posts"}
    assert schema["users"]["primary_keys"] == ["id"]
    assert schema["posts"]["foreign_keys"] == [
        {"column": "user_id", "ref_table": "users", "ref_column": "id"}
    ]


def test_column_text():
    col = {"name": "total_amount", "type": "REAL"}
    assert column_text("orders", col) == "orders.total_amount (REAL)"


def test_format_schema_prompt():
    schema = {
        "orders": {"columns": [{"name": "order_id", "type": "INTEGER"}]},
        "customers": {"columns": [{"name": "customer_id", "type": "INTEGER"}]},
    }
    join_paths = [
        {
            "from_table": "orders", "from_col": "customer_id",
            "to_table": "customers", "to_col": "customer_id",
        }
    ]
    prompt = format_schema_prompt(schema, ["orders", "customers"], join_paths)
    assert "orders" in prompt
    assert "JOIN" in prompt or "=" in prompt
    assert "orders.customer_id = customers.customer_id" in prompt
