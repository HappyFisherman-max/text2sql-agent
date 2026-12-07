"""MCP（Model Context Protocol）Server：把 Text-to-SQL 能力封装成标准工具。

MCP 是 Anthropic 提出的「工具标准化协议」，类比"工具的 USB 接口"——
任何支持 MCP 的 client（Claude Desktop、Cursor 等）都能通过统一协议
调用这里的工具，无需关心底层实现（SQLite、Qdrant、Neo4j 全被封装）。

启动（开发调试）：
    mcp run mcp_server.py
    # 或 python mcp_server.py（stdio 传输，供 MCP client 连接）
"""
import json

from mcp.server.fastmcp import FastMCP

import config
from agent.agent import run_agent
from schema_linking.schema import parse_schema
from tools.execute_sql import execute_sql as _execute_sql
from tools.get_schema import get_table_schema as _get_table_schema

# FastMCP 实例：名字会显示在 MCP client 的工具来源里
mcp = FastMCP("text2sql")


@mcp.tool()
def execute_sql(sql: str) -> str:
    """执行只读 SQL 查询（SELECT），返回列名和结果行。

    Args:
        sql: 只读 SELECT 语句，例如 "SELECT * FROM products"
    """
    result = _execute_sql(sql, config.DB_PATH)
    return json.dumps(result, ensure_ascii=False)


@mcp.tool()
def get_table_schema(table: str) -> str:
    """查询某张表的结构（字段名、类型、主键、外键）。

    Args:
        table: 表名，例如 "products"
    """
    result = _get_table_schema(table, config.DB_PATH)
    return json.dumps(result, ensure_ascii=False)


@mcp.tool()
def list_tables() -> str:
    """列出数据库中的所有表名。"""
    schema = parse_schema(config.DB_PATH)
    return json.dumps(list(schema.keys()), ensure_ascii=False)


@mcp.tool()
def query(question: str) -> str:
    """用自然语言查询数据库（走完整 Text-to-SQL agent 流程）。

    内部会执行 Schema Linking（Qdrant 语义 + Neo4j 图）、多 Agent 生成、
    报错反思闭环、结果解读，返回生成的 SQL + 结果 + 解读。

    Args:
        question: 自然语言问题，例如 "各品类销售额是多少？"
    """
    result = run_agent(question)
    if "error" in result:
        return json.dumps(result, ensure_ascii=False)
    return json.dumps(
        {
            "sql": result["sql"],
            "columns": result["columns"],
            "rows": result["rows"],
            "answer": result["answer"],
            "chart_type": result["chart_type"],
        },
        ensure_ascii=False,
    )


if __name__ == "__main__":
    mcp.run()
