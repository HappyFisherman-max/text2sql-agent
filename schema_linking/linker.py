"""整合双路检索，返回候选 schema 供 SQL 生成。

双路：
1. 语义路（Qdrant + embedding）：问题 → 向量 → 召回最相关的表
2. 结构路（Neo4j）：相关表之间用外键图找 JOIN 路径

容错降级：
- Qdrant / embedding 挂 → 降级为「按规则列全表（截断 top_k）」
- Neo4j 挂 → 降级为「无 JOIN 提示，只靠语义检索」
降级情况记录在返回的 degraded 字段里，绝不静默失败。
"""
from schema_linking import embedding, qdrant_search, neo4j_graph


def link_schema(question: str, schema: dict, top_k: int = 5, enable_graph: bool = True) -> dict:
    """双路检索（带降级）。

    enable_graph=False 时跳过 Neo4j 图检索（用于消融实验）。
    返回:
        {"tables": [str, ...], "join_paths": [...], "degraded": [str, ...]}
    """
    degraded = []

    # 语义路：Qdrant 召回相关表；挂了降级为全表截断
    try:
        query_vec = embedding.embed_query(question)
        ranked = qdrant_search.search_tables(query_vec, top_k=top_k)
        table_names = [name for name, _ in ranked]
    except Exception as e:  # noqa: BLE001
        degraded.append(f"语义检索降级（{type(e).__name__}）：按规则列全表")
        table_names = list(schema.keys())[:top_k]

    # 结构路：Neo4j 找 JOIN 路径；挂了降级为无 JOIN 提示
    join_paths = []
    if enable_graph:
        try:
            seen = set()
            for i in range(len(table_names)):
                for j in range(i + 1, len(table_names)):
                    path = neo4j_graph.find_join_path(table_names[i], table_names[j])
                    if not path:
                        continue
                    for join in path:
                        key = frozenset([
                            (join["from_table"], join["from_col"]),
                            (join["to_table"], join["to_col"]),
                        ])
                        if key not in seen:
                            seen.add(key)
                            join_paths.append(join)
        except Exception as e:  # noqa: BLE001
            degraded.append(f"图检索降级（{type(e).__name__}）：无 JOIN 提示")

    return {"tables": table_names, "join_paths": join_paths, "degraded": degraded}


def format_schema_prompt(schema: dict, tables: list, join_paths: list) -> str:
    """把候选 schema 格式化成给 LLM 的 prompt 片段（精确表结构 + JOIN 条件 + 值示例）。"""
    lines = []
    for table in tables:
        info = schema[table]
        col_strs = []
        for c in info["columns"]:
            s = f"{c['name']} {c['type']}"
            if c.get("values"):
                s += f"（值：{'/'.join(map(str, c['values']))}）"
            col_strs.append(s)
        cols = ", ".join(col_strs)
        lines.append(f"表 {table}({cols})")
    if join_paths:
        lines.append("表间关系（JOIN 条件）：")
        for jp in join_paths:
            lines.append(
                f"  {jp['from_table']}.{jp['from_col']} = {jp['to_table']}.{jp['to_col']}"
            )
    return "\n".join(lines)
