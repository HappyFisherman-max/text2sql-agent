"""消融实验：量化三路 RAG 的贡献（困难场景版）。

在困难库（12 张表，category 用代码 dg/fs/jd）上对比 4 组配置，
让「值困难」「表困难」真正暴露 LLM 在缺少 RAG 时的失误。

用法：
    python scripts/load_hard_data.py
    python scripts/init_index.py data/hard_db.db
    python -m eval.ablation
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.agents import generate_sql  # noqa: E402
from eval.execution_accuracy import execution_accuracy, _run_sql  # noqa: E402
from schema_linking import linker  # noqa: E402
from schema_linking.linker import format_schema_prompt  # noqa: E402
from schema_linking.schema import parse_schema  # noqa: E402

HARD_DB = str(Path(__file__).resolve().parent.parent / "data" / "very_hard_db.db")
MAX_REFLECT = 3

# 困难评测对：category 用代码 dg/fs/jd（数码/服饰/家电），
# 无 Value Linking 时 LLM 会猜中文值（'数码'），导致 WHERE 条件错误。
HARD_BENCHMARK = [
    ("有多少个客户？", "SELECT COUNT(*) FROM customers"),
    ("北京有哪些客户？", "SELECT name FROM customers WHERE city = '北京'"),
    ("数码类产品的平均价格是多少？", "SELECT AVG(unit_price) FROM products WHERE category = 'dg'"),
    ("服饰类产品有多少个？", "SELECT COUNT(*) FROM products WHERE category = 'fs'"),
    ("家电类产品的销售总额是多少？", "SELECT SUM(oi.quantity * p.unit_price) FROM order_items oi JOIN products p ON oi.product_id = p.product_id WHERE p.category = 'jd'"),
    ("各品类的销售总额是多少？", "SELECT p.category, SUM(oi.quantity * p.unit_price) FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.category"),
    ("购买了数码产品的客户有哪些？", "SELECT DISTINCT c.name FROM customers c JOIN orders o ON c.customer_id = o.customer_id JOIN order_items oi ON o.order_id = oi.order_id JOIN products p ON oi.product_id = p.product_id WHERE p.category = 'dg'"),
    ("每个客户下了多少个订单？", "SELECT c.name, COUNT(o.order_id) FROM customers c LEFT JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.name"),
    ("销量最高的产品是哪个？", "SELECT p.name, SUM(oi.quantity) FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.name ORDER BY SUM(oi.quantity) DESC LIMIT 1"),
    ("没有下过订单的客户有哪些？", "SELECT name FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)"),
]


def _all_joins(schema: dict) -> list:
    joins = []
    for table, info in schema.items():
        for fk in info["foreign_keys"]:
            joins.append({
                "from_table": table, "from_col": fk["column"],
                "to_table": fk["ref_table"], "to_col": fk["ref_column"],
            })
    return joins


def _build_schema_prompt(question, db_path, enable_schema_linking, enable_graph,
                         enable_value_linking):
    schema = parse_schema(db_path, sample_values=enable_value_linking)

    if enable_schema_linking:
        linked = linker.link_schema(question, schema, top_k=5, enable_graph=enable_graph)
        tables = linked["tables"]
        join_paths = linked["join_paths"]
    else:
        tables = list(schema.keys())
        join_paths = _all_joins(schema) if enable_graph else []

    return format_schema_prompt(schema, tables, join_paths), len(tables)


def eval_one(question, gold_sql, db_path, **flags):
    schema_prompt, table_count = _build_schema_prompt(question, db_path, **flags)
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

    return execution_accuracy(sql, gold_sql, db_path), table_count


def main() -> None:
    configs = [
        ("完整系统（三路 RAG）", dict(enable_schema_linking=True, enable_graph=True, enable_value_linking=True)),
        ("无 Schema Linking", dict(enable_schema_linking=False, enable_graph=True, enable_value_linking=True)),
        ("无 Neo4j（结构路）", dict(enable_schema_linking=True, enable_graph=False, enable_value_linking=True)),
        ("无 Value Linking（值路）", dict(enable_schema_linking=True, enable_graph=True, enable_value_linking=False)),
    ]

    print(f"消融实验（{len(HARD_BENCHMARK)} 题，12 张表困难库，category 用代码）\n")
    results = {}
    for name, flags in configs:
        exec_acc = 0
        total = 0
        total_tables = 0
        for question, gold_sql in HARD_BENCHMARK:
            ea, table_count = eval_one(question, gold_sql, HARD_DB, **flags)
            exec_acc += int(ea)
            total_tables += table_count
            total += 1
        avg_tables = total_tables / total if total else 0
        results[name] = exec_acc / total if total else 0
        print(f"{name:22s}  Exec Acc: {exec_acc}/{total} = {exec_acc/total:6.2%}   平均表数: {avg_tables:.1f}")

    print("\n=== 各组件贡献（相比完整系统）===")
    full = results["完整系统（三路 RAG）"]
    for name, acc in results.items():
        if name != "完整系统（三路 RAG）":
            print(f"  {name}: 准确率下降 {(full - acc) * 100:.2f}%")


if __name__ == "__main__":
    main()
