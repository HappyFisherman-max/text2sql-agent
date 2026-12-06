"""用阿里 text-embedding-v3 生成文本向量。

text-embedding-v3 支持 text_type 参数：
- "query"：检索时的问题向量
- "document"：索引时的文档/字段向量
这是 text-embedding-v3 相对旧版 embedding 的关键优化——检索场景下
query 和 document 用不同的编码策略，召回更准。
"""
import dashscope
from dashscope import TextEmbedding

import config


def embed_texts(texts: list, text_type: str = "document") -> list:
    """批量生成向量（自动分片，阿里限制单次最多 10 个）。

    阿里 text-embedding-v3 单次请求最多 10 个 input（batch size 上限），
    超过会报 InvalidParameter。这里按 batch_size=10 分片循环调用，
    保证字段再多也能正常生成。
    """
    if not texts:
        return []
    dashscope.api_key = config.DASHSCOPE_API_KEY
    embeddings = []
    batch_size = 10  # 阿里 text-embedding-v3 单次调用上限
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        resp = TextEmbedding.call(
            model=config.EMBEDDING_MODEL,
            input=batch,
            text_type=text_type,
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"embedding 调用失败: code={resp.code}, message={resp.message}"
            )
        embeddings.extend(item["embedding"] for item in resp.output["embeddings"])
    return embeddings


def embed_query(text: str) -> list:
    """生成单条问题向量（query 模式）。"""
    return embed_texts([text], text_type="query")[0]
