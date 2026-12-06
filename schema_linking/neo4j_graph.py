"""Neo4j 图检索：表间外键关系，找 JOIN 路径。

把表建模成节点，外键建模成边，这样「用户问题涉及哪几张表、
它们怎么 JOIN」就能用图的最短路径算法确定——而不是让 LLM 自己猜
JOIN 关系。这是 GraphRAG 思想在 Text-to-SQL 的落地。
"""
from neo4j import GraphDatabase

import config


def _driver():
    return GraphDatabase.driver(
        config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD)
    )


def init_graph(schema: dict) -> None:
    """建图：每个表一个 :Table 节点，外键一条 :REFERENCES 边。

    边属性冗余存了表名（from_table/from_col/to_table/to_col），
    这样后续无向遍历时直接读属性，不依赖遍历方向。
    """
    driver = _driver()
    with driver.session() as session:
        session.run("MATCH (n:Table) DETACH DELETE n")  # 清空重建
        for table in schema:
            session.run("CREATE (:Table {name: $name})", name=table)
        for table, info in schema.items():
            for fk in info["foreign_keys"]:
                session.run(
                    """
                    MATCH (a:Table {name: $from}), (b:Table {name: $to})
                    CREATE (a)-[:REFERENCES {
                        from_table: $from, from_col: $from_col,
                        to_table: $to, to_col: $to_col
                    }]->(b)
                    """,
                    {"from": table, "to": fk["ref_table"],
                     "from_col": fk["column"], "to_col": fk["ref_column"]},
                )
    driver.close()


def find_join_path(from_table: str, to_table: str) -> list | None:
    """找 from_table 到 to_table 的最短 JOIN 路径（无向遍历）。

    返回:
        [{"from_table","from_col","to_table","to_col"}, ...]，每项是一个 JOIN 条件；
        无路径返回 None。JOIN 是等值连接，所以用无向遍历（-[:REFERENCES]-）。
    """
    driver = _driver()
    joins = None
    with driver.session() as session:
        result = session.run(
            """
            MATCH path = shortestPath(
                (a:Table {name: $from})-[:REFERENCES*1..5]-(b:Table {name: $to})
            )
            RETURN path
            """,
            {"from": from_table, "to": to_table},
        )
        record = result.single()
        if record is not None:
            joins = [
                {
                    "from_table": rel["from_table"],
                    "from_col": rel["from_col"],
                    "to_table": rel["to_table"],
                    "to_col": rel["to_col"],
                }
                for rel in record["path"].relationships
            ]
    driver.close()
    return joins
