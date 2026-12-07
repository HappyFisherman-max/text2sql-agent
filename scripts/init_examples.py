"""把 Q-SQL 示例灌进 Qdrant（few-shot 知识库）。

运行：python scripts/init_examples.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qdrant_client.models import PointStruct  # noqa: E402

from schema_linking import embedding, few_shot  # noqa: E402

EXAMPLES_PATH = Path(__file__).resolve().parent.parent / "data" / "qa_examples.json"


def main() -> None:
    examples = json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))
    questions = [ex["question"] for ex in examples]

    # 示例的 question 用 query 模式编码（检索时是 question 匹配 question）
    vectors = embedding.embed_texts(questions, text_type="query")
    dim = len(vectors[0])
    few_shot.init_collection(dim)

    points = [
        PointStruct(
            id=i, vector=vec,
            payload={"question": ex["question"], "sql": ex["sql"]},
        )
        for i, (vec, ex) in enumerate(zip(vectors, examples))
    ]
    few_shot.upsert_examples(points)
    print(f"few-shot 示例灌入 {len(points)} 条")


if __name__ == "__main__":
    main()
