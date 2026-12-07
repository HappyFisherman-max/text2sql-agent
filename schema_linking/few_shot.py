"""Few-shot 示例检索：从知识库召回相似的「问题 → SQL」示例。

这是 Text-to-SQL 的第四路增强（前三路是 Schema Linking 语义路、
Neo4j 结构路、Value Linking 值路）——检索相似的历史问答对，让 LLM
学习查询模式（WHERE 怎么写、JOIN 怎么连、GROUP BY 怎么分组）。

few-shot 是提升复杂查询准确率最有效的手段之一。
"""
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

import config
from schema_linking import embedding

COLLECTION = "qa_examples"


def _client() -> QdrantClient:
    return QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY)


def init_collection(dim: int) -> None:
    client = _client()
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )


def upsert_examples(points: list) -> None:
    _client().upsert(collection_name=COLLECTION, points=points)


def search_examples(question: str, top_k: int = 3) -> list:
    """检索最相似的 Q-SQL 示例，返回 [{question, sql}]。"""
    query_vec = embedding.embed_query(question)
    hits = _client().search(
        collection_name=COLLECTION, query_vector=query_vec, limit=top_k
    )
    return [
        {"question": hit.payload["question"], "sql": hit.payload["sql"]}
        for hit in hits
    ]


def format_examples(examples: list) -> str:
    """把示例格式化成 few-shot prompt 片段。"""
    if not examples:
        return ""
    lines = ["【查询示例】"]
    for ex in examples:
        lines.append(f"问题：{ex['question']}\nSQL：{ex['sql']}")
    return "\n".join(lines)
