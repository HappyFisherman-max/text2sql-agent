"""Qdrant 语义检索：字段级召回，聚合到表。

思路：把每个「字段」做成一个向量点（表名 + 字段名 + 类型），
检索时按字段语义命中，再聚合到表，返回最相关的 top_k 张表。
这比"整表一个向量"更精准——问题可能只命中某张表的一个字段。
"""
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

import config

COLLECTION = "schema_embeddings"


def _client() -> QdrantClient:
    return QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY)


def init_collection(dim: int) -> None:
    """创建 collection（幂等，已存在则跳过）。"""
    client = _client()
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )


def upsert_points(points: list) -> None:
    """批量写入向量点。points: list[PointStruct]"""
    _client().upsert(collection_name=COLLECTION, points=points)


def search_tables(query_vector: list, top_k: int = 5) -> list:
    """召回相关表。

    返回: [(table_name, {"score": float, "columns": [column, ...]}), ...]，按分数降序。
    """
    # 多召回一些字段，聚合到表后再截断，避免某张表被少数高分字段独占
    hits = _client().search(
        collection_name=COLLECTION,
        query_vector=query_vector,
        limit=top_k * 3,
    )
    tables: dict = {}
    for hit in hits:
        table = hit.payload["table"]
        column = hit.payload["column"]
        tables.setdefault(table, {"score": 0.0, "columns": []})
        tables[table]["score"] = max(tables[table]["score"], hit.score)
        if column not in tables[table]["columns"]:
            tables[table]["columns"].append(column)

    ranked = sorted(tables.items(), key=lambda kv: kv[1]["score"], reverse=True)
    return ranked[:top_k]
