"""造困难库（12 张表），用于真正体现 RAG 价值的消融实验。

设计两个"困难点"：
1. 值困难：products.category 用代码（dg/fs/jd），LLM 猜不出代码对应什么，
   必须靠 Value Linking 采样真实值才能正确生成 WHERE 条件。
2. 表困难：加语义相似表（sales_2023/sales_2024/sales_archive 等），
   LLM 无 Schema Linking 时会混淆，检索才能精确召回相关表。
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "hard_db.db"


def create_hard_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # ===== 4 张核心订单表（category 用代码，制造值困难）=====
    cur.executescript(
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY, name TEXT, city TEXT, signup_date TEXT
        );
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY, name TEXT, category TEXT, unit_price REAL
        );
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
        CREATE TABLE order_items (
            item_id INTEGER PRIMARY KEY, order_id INTEGER, product_id INTEGER, quantity INTEGER,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
        """
    )
    # category 用代码 dg/fs/jd（数码/服饰/家电）
    cur.executescript(
        """
        INSERT INTO customers VALUES
            (1, '张三', '北京', '2024-01-15'),
            (2, '李四', '上海', '2024-02-20'),
            (3, '王五', '广州', '2024-03-10'),
            (4, '赵六', '北京', '2024-04-05');
        INSERT INTO products VALUES
            (1, 'iPhone 15', 'dg', 6999),
            (2, 'MacBook Air', 'dg', 8999),
            (3, '运动鞋', 'fs', 599),
            (4, '羽绒服', 'fs', 1299),
            (5, '咖啡机', 'jd', 1599);
        INSERT INTO orders VALUES
            (1, 1, '2024-05-01'),
            (2, 2, '2024-05-10'),
            (3, 3, '2024-06-01'),
            (4, 1, '2024-06-15'),
            (5, 4, '2024-07-01');
        INSERT INTO order_items VALUES
            (1, 1, 1, 1), (2, 1, 3, 2), (3, 2, 2, 1),
            (4, 3, 4, 1), (5, 3, 5, 1), (6, 4, 1, 1), (7, 5, 3, 3);
        """
    )

    # ===== 8 张语义相似干扰表（制造表困难）=====
    similar_tables = {
        "sales_2023": "region TEXT, amount REAL, month TEXT",
        "sales_2024": "region TEXT, amount REAL, month TEXT",
        "sales_archive": "region TEXT, amount REAL, month TEXT",
        "product_catalog": "catalog_id INTEGER, title TEXT, sku TEXT",
        "product_detail": "detail_id INTEGER, description TEXT, specs TEXT",
        "customer_backup": "cust_id INTEGER, full_name TEXT, phone TEXT",
        "order_history": "hist_id INTEGER, order_ref TEXT, note TEXT",
        "price_list": "price_id INTEGER, item_code TEXT, list_price REAL",
    }
    for table, cols in similar_tables.items():
        cur.execute(f"CREATE TABLE {table} ({cols})")
        cur.execute(f"INSERT INTO {table} VALUES (1, 'sample', 0.0)")

    conn.commit()
    conn.close()
    print(f"困难库已创建：{DB_PATH}（{4 + len(similar_tables)} 张表，category 用代码）")


if __name__ == "__main__":
    create_hard_db()
