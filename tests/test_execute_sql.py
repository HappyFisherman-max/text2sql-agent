"""SQL 安全拦截与执行的纯逻辑测试（不依赖外部服务）。"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.execute_sql import check_sql_safety, execute_sql  # noqa: E402


def test_select_is_safe():
    assert check_sql_safety("SELECT * FROM orders") is None


def test_block_drop():
    assert "DROP" in check_sql_safety("DROP TABLE orders")


def test_block_delete():
    assert "DELETE" in check_sql_safety("DELETE FROM orders WHERE 1=1")


def test_block_update():
    assert "SELECT" in check_sql_safety("UPDATE orders SET x = 1")


def test_block_dangerous_in_subquery():
    """子查询里的危险操作也要拦。"""
    assert "DELETE" in check_sql_safety("SELECT * FROM (DELETE FROM orders)")


def test_execute_sql_ok(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE t (a INTEGER, b TEXT)")
    conn.execute("INSERT INTO t VALUES (1, 'x')")
    conn.commit()
    conn.close()

    result = execute_sql("SELECT * FROM t", str(db))
    assert result["ok"] is True
    assert result["columns"] == ["a", "b"]
    assert result["rows"] == [[1, "x"]]


def test_execute_sql_unknown_column(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE t (a INTEGER)")
    conn.commit()
    conn.close()

    result = execute_sql("SELECT not_exist FROM t", str(db))
    assert result["ok"] is False
    assert "no such column" in result["error"]
