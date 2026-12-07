"""会话持久化存储：SQLite 存多轮对话历史。

选型对比（为什么用 SQLite 而不是内存/Redis/JSON 文件）：
- 内存 dict：进程重启就丢，不满足"持久化"
- JSON 文件：并发读写有竞态，多会话查询弱
- Redis：需要额外起服务，项目已有 Qdrant/Neo4j 不想再加依赖
- SQLite：项目已用 sqlite3，零额外依赖，单文件、支持 SQL 查询、事务保证一致性

每行存一个会话：conversation_id -> 精简历史 [{question, sql, answer}]（JSON 序列化）。
"""
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "sessions.db"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS conversations (
            conversation_id TEXT PRIMARY KEY,
            history TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    return conn


def save_conversation(conversation_id: str, history: list) -> None:
    """保存会话（INSERT OR REPLACE：同一 id 再次保存时覆盖，实现幂等更新）。"""
    conn = _connect()
    conn.execute(
        "INSERT OR REPLACE INTO conversations (conversation_id, history, updated_at) "
        "VALUES (?, ?, datetime('now'))",
        (conversation_id, json.dumps(history, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()


def load_conversation(conversation_id: str) -> list:
    """读取会话历史，不存在返回空列表。"""
    conn = _connect()
    row = conn.execute(
        "SELECT history FROM conversations WHERE conversation_id = ?",
        (conversation_id,),
    ).fetchone()
    conn.close()
    return json.loads(row[0]) if row else []


def delete_conversation(conversation_id: str) -> None:
    """删除会话（用户清空对话）。"""
    conn = _connect()
    conn.execute(
        "DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,)
    )
    conn.commit()
    conn.close()


def list_conversations() -> list:
    """列出所有会话（按更新时间倒序）。"""
    conn = _connect()
    rows = conn.execute(
        "SELECT conversation_id, updated_at FROM conversations ORDER BY updated_at DESC"
    ).fetchall()
    conn.close()
    return rows
