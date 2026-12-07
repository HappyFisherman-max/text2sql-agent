"""初始化索引：解析 schema → 灌 Qdrant 向量 + 建 Neo4j 图。

运行：python scripts/init_index.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from schema_linking import embedding, qdrant_search, neo4j_graph  # noqa: E402
from schema_linking.schema import parse_schema, column_text  # noqa: E402
from qdrant_client.models import PointStruct  # noqa: E402


def main() -> None:
    db_path = sys.argv[1] if len(sys.argv) > 1 else config.DB_PATH
    schema = parse_schema(db_path)
    print(f"解析 {db_path} 到 {len(schema)} 张表")

    # 1. 生成字段向量，灌 Qdrant
    texts = []
    meta = []  # (table, column)
    for table, info in schema.items():
        for col in info["columns"]:
            texts.append(column_text(table, col))
            meta.append((table, col["name"]))

    vectors = embedding.embed_texts(texts, text_type="document")
    dim = len(vectors[0])
    qdrant_search.init_collection(dim)

    points = [
        PointStruct(id=i, vector=vec, payload={"table": table, "column": column})
        for i, (vec, (table, column)) in enumerate(zip(vectors, meta))
    ]
    qdrant_search.upsert_points(points)
    print(f"Qdrant 灌入 {len(points)} 个字段向量（dim={dim}）")

    # 2. 建 Neo4j 图
    neo4j_graph.init_graph(schema)
    print("Neo4j 外键图建好")


if __name__ == "__main__":
    main()
