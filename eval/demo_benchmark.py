"""自建评测集（demo.db）+ Spider 同款 Execution Accuracy 指标。

为什么自建：Spider 官方数据库文件（.sqlite）只在 Google Drive（约 206MB，
国内难访问），GitHub 仓库和 HuggingFace 都只有 question+SQL+schema，没有
数据库内容。而 Execution Accuracy 必须执行 SQL，缺数据库文件就测不了。

因此用项目自带的 demo.db（电商库，4 张表）构造评测对，指标沿用 Spider 的
Execution Accuracy / Exact Match，评测逻辑（生成→执行→比对结果集）完全一致。
评测隔离「SQL 生成 + 反思」能力：给完整 schema，不走 Schema Linking。

用法：python -m eval.demo_benchmark
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from agent.agents import generate_sql  # noqa: E402
from eval.execution_accuracy import execution_accuracy, _run_sql  # noqa: E402
from eval.exact_match import exact_match  # noqa: E402
from schema_linking.linker import format_schema_prompt  # noqa: E402
from schema_linking.schema import parse_schema  # noqa: E402

MAX_REFLECT = 3

# (问题, 标准答案 SQL) —— 覆盖单表/筛选/聚合/GROUP BY/多表 JOIN/HAVING/子查询/排序
BENCHMARK = [
    ("有多少个客户？", "SELECT COUNT(*) FROM customers"),
    ("北京有哪些客户？", "SELECT name FROM customers WHERE city = '北京'"),
    ("产品分为多少个品类？", "SELECT COUNT(DISTINCT category) FROM products"),
    ("价格最高的产品是什么？", "SELECT name, unit_price FROM products ORDER BY unit_price DESC LIMIT 1"),
    ("数码类产品的平均价格是多少？", "SELECT AVG(unit_price) FROM products WHERE category = '数码'"),
    ("每个品类各有多少个产品？", "SELECT category, COUNT(*) FROM products GROUP BY category"),
    ("总共有多少个订单？", "SELECT COUNT(*) FROM orders"),
    ("每个城市有多少个客户？", "SELECT city, COUNT(*) FROM customers GROUP BY city"),
    ("每个客户下了多少个订单？", "SELECT c.name, COUNT(o.order_id) FROM customers c LEFT JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.name"),
    ("各品类的销售总额是多少？", "SELECT p.category, SUM(oi.quantity * p.unit_price) FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.category"),
    ("5月份的订单有多少个？", "SELECT COUNT(*) FROM orders WHERE order_date >= '2024-05-01' AND order_date < '2024-06-01'"),
    ("订单数量超过1个的客户有哪些？", "SELECT c.name FROM customers c JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.name HAVING COUNT(*) > 1"),
    ("购买了数码产品的客户有哪些？", "SELECT DISTINCT c.name FROM customers c JOIN orders o ON c.customer_id = o.customer_id JOIN order_items oi ON o.order_id = oi.order_id JOIN products p ON oi.product_id = p.product_id WHERE p.category = '数码'"),
    ("销量最高的产品是哪个？", "SELECT p.name, SUM(oi.quantity) FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.name ORDER BY SUM(oi.quantity) DESC LIMIT 1"),
    ("没有下过订单的客户有哪些？", "SELECT name FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)"),
]


def _full_schema_prompt(schema: dict) -> str:
    """完整 schema（所有表 + 外键），评测不走 Schema Linking。"""
    tables = list(schema.keys())
    join_paths = []
    for table, info in schema.items():
        for fk in info["foreign_keys"]:
            join_paths.append({
                "from_table": table, "from_col": fk["column"],
                "to_table": fk["ref_table"], "to_col": fk["ref_column"],
            })
    return format_schema_prompt(schema, tables, join_paths)


def eval_one(question: str, gold_sql: str, db_path: str, schema_prompt: str) -> tuple:
    """生成（含反思）→ 计算 Execution Accuracy + Exact Match，返回生成的 SQL。"""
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

    return execution_accuracy(sql, gold_sql, db_path), exact_match(sql, gold_sql), sql


def main() -> None:
    schema = parse_schema(config.DB_PATH, sample_values=True)
    schema_prompt = _full_schema_prompt(schema)

    exec_acc = 0
    exact = 0
    total = 0

    for question, gold_sql in BENCHMARK:
        ea, em, gen_sql = eval_one(question, gold_sql, config.DB_PATH, schema_prompt)
        total += 1
        exec_acc += int(ea)
        exact += int(em)
        mark = "✓" if ea else "✗"
        print(f"[{total}] {mark} {question}")

        # 答错的题打印详情，便于定位是值错、JOIN 错还是聚合错
        if not ea:
            print(f"    标准SQL: {gold_sql}")
            print(f"    生成SQL: {gen_sql}")
            print(f"    标准结果: {_run_sql(config.DB_PATH, gold_sql)['rows']}")
            print(f"    生成结果: {_run_sql(config.DB_PATH, gen_sql)['rows']}")

    if total:
        print(f"\nExecution Accuracy: {exec_acc}/{total} = {exec_acc / total:.2%}")
        print(f"Exact Match:        {exact}/{total} = {exact / total:.2%}")


if __name__ == "__main__":
    main()
