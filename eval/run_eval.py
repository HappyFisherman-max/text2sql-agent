"""Spider 评测入口：执行准确率 + 精确匹配。

用法：
    python scripts/download_spider.py        # 先下载数据集
    python -m eval.run_eval --limit 50       # 跑 50 题评测

说明：评测隔离「SQL 生成 + 反思」能力——用 Spider 的完整 schema（tables.json）
直接生成 SQL，不走 Qdrant/Neo4j（那是 Schema Linking 层，单独评估）。
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.agents import generate_sql  # noqa: E402
from eval import spider  # noqa: E402
from eval.execution_accuracy import execution_accuracy, _run_sql  # noqa: E402
from eval.exact_match import exact_match  # noqa: E402

SPIDER_DIR = Path(__file__).resolve().parent.parent / "data" / "spider"
DEV_PATH = SPIDER_DIR / "evaluation_examples" / "examples" / "dev.json"
TABLES_PATH = SPIDER_DIR / "evaluation_examples" / "examples" / "tables.json"

MAX_REFLECT = 3


def eval_one(question: str, gold_sql: str, db_path: str, schema_prompt: str) -> tuple:
    """评测单个问题：生成（含反思闭环）→ 计算两个指标。"""
    prompt = schema_prompt
    sql = ""
    for _ in range(MAX_REFLECT + 1):
        gen = generate_sql(question, prompt)
        sql = gen.get("sql", "").strip()
        if not sql:
            continue
        result = _run_sql(db_path, sql)
        if result["ok"]:
            break
        prompt += f"\n\n上一次 SQL 执行报错：{result['error']}\n请修正后重新输出 JSON。"

    return execution_accuracy(sql, gold_sql, db_path), exact_match(sql, gold_sql)


def main() -> None:
    parser = argparse.ArgumentParser(description="Spider 评测")
    parser.add_argument("--limit", type=int, default=50, help="评测题目数量")
    args = parser.parse_args()

    if not DEV_PATH.exists():
        print("未找到 Spider 数据集，请先运行：python scripts/download_spider.py")
        return

    dev = spider.load_dev(DEV_PATH)
    tables = {t["db_id"]: t for t in spider.load_tables(TABLES_PATH)}

    exec_acc = 0
    exact = 0
    total = 0

    for item in dev[: args.limit]:
        db_id = item["db_id"]
        if db_id not in tables:
            continue
        schema_prompt = spider.format_schema_from_tables(tables[db_id])
        db_path = spider.db_path_of(SPIDER_DIR, db_id)

        ea, em = eval_one(item["question"], item["query"], db_path, schema_prompt)
        total += 1
        exec_acc += int(ea)
        exact += int(em)

        mark = "✓" if ea else "✗"
        print(f"[{total}] {mark} {item['question'][:60]}")

    if total:
        print(f"\nExecution Accuracy: {exec_acc}/{total} = {exec_acc / total:.2%}")
        print(f"Exact Match:        {exact}/{total} = {exact / total:.2%}")


if __name__ == "__main__":
    main()
