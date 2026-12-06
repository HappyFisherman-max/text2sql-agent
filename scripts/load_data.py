"""创建演示数据库（电商订单场景）。

表结构：customers（客户）/ products（商品）/ orders（订单）/ order_items（明细）
含外键关系，用于展示 Neo4j 图检索 JOIN 路径。
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "demo.db"

DEMO_DATA = """
INSERT INTO customers VALUES
    (1, '张三', '北京', '2024-01-15'),
    (2, '李四', '上海', '2024-02-20'),
    (3, '王五', '广州', '2024-03-10'),
    (4, '赵六', '北京', '2024-04-05');

INSERT INTO products VALUES
    (1, 'iPhone 15', '数码', 6999),
    (2, 'MacBook Air', '数码', 8999),
    (3, '运动鞋', '服饰', 599),
    (4, '羽绒服', '服饰', 1299),
    (5, '咖啡机', '家电', 1599);

INSERT INTO orders VALUES
    (1, 1, '2024-05-01'),
    (2, 2, '2024-05-10'),
    (3, 3, '2024-06-01'),
    (4, 1, '2024-06-15'),
    (5, 4, '2024-07-01');

INSERT INTO order_items VALUES
    (1, 1, 1, 1),
    (2, 1, 3, 2),
    (3, 2, 2, 1),
    (4, 3, 4, 1),
    (5, 3, 5, 1),
    (6, 4, 1, 1),
    (7, 5, 3, 3);
"""


def create_demo_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT,
            city TEXT,
            signup_date TEXT
        );
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            name TEXT,
            category TEXT,
            unit_price REAL
        );
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            order_date TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
        CREATE TABLE order_items (
            item_id INTEGER PRIMARY KEY,
            order_id INTEGER,
            product_id INTEGER,
            quantity INTEGER,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
        """
    )
    cur.executescript(DEMO_DATA)

    conn.commit()
    conn.close()
    print(f"演示数据库已创建：{DB_PATH}")


if __name__ == "__main__":
    create_demo_db()
