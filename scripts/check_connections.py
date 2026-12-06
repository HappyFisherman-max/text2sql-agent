"""检查四个外部服务的连通性：DeepSeek / Qdrant / Neo4j / 阿里 embedding。

运行：python scripts/check_connections.py
"""
import sys
from pathlib import Path

# 让项目根目录可被 import（config.py 在根目录）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import (  # noqa: E402
    DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL,
    QDRANT_URL, QDRANT_API_KEY,
    NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD,
    DASHSCOPE_API_KEY, EMBEDDING_MODEL,
)


def check_deepseek() -> str:
    from openai import OpenAI
    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
    resp = client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[{"role": "user", "content": "ping"}],
        max_tokens=5,
    )
    return f"DeepSeek OK: {resp.choices[0].message.content!r}"


def check_qdrant() -> str:
    from qdrant_client import QdrantClient
    client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
    collections = client.get_collections().collections
    return f"Qdrant OK: {len(collections)} 个 collection"


def check_neo4j() -> str:
    from neo4j import GraphDatabase
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    driver.verify_connectivity()
    driver.close()
    return "Neo4j OK"


def check_dashscope() -> str:
    import dashscope
    dashscope.api_key = DASHSCOPE_API_KEY
    resp = dashscope.TextEmbedding.call(
        model=EMBEDDING_MODEL,
        input="ping",
        text_type="query",
    )
    dim = len(resp.output["embeddings"][0]["embedding"])
    return f"DashScope embedding OK: dim={dim}"


def main() -> None:
    checks = [
        ("DeepSeek", check_deepseek),
        ("Qdrant", check_qdrant),
        ("Neo4j", check_neo4j),
        ("DashScope embedding", check_dashscope),
    ]
    for name, fn in checks:
        try:
            print(f"[OK]   {fn()}")
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {name}: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
