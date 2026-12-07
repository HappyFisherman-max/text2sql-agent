"""造极困难库（28 张表），体现 Schema Linking 的准确率价值。

设计：核心 4 张订单表 + 24 张「名字高度相似」的干扰表
（product_* / sales_* / customer_* / order_*），让 LLM 在全表时混淆选错表，
而 Schema Linking（Qdrant 语义检索）能精确召回正确的表。
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "very_hard_db.db"


def create_very_hard_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # ===== 4 张核心订单表（category 用代码，保持值困难）=====
    cur.executescript(
        """
        CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, city TEXT, signup_date TEXT);
        CREATE TABLE products (product_id INTEGER PRIMARY KEY, name TEXT, category TEXT, unit_price REAL);
        CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id));
        CREATE TABLE order_items (item_id INTEGER PRIMARY KEY, order_id INTEGER, product_id INTEGER, quantity INTEGER,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id));
        """
    )
    cur.executescript(
        """
        INSERT INTO customers VALUES
            (1, '张三', '北京', '2024-01-15'), (2, '李四', '上海', '2024-02-20'),
            (3, '王五', '广州', '2024-03-10'), (4, '赵六', '北京', '2024-04-05');
        INSERT INTO products VALUES
            (1, 'iPhone 15', 'dg', 6999), (2, 'MacBook Air', 'dg', 8999),
            (3, '运动鞋', 'fs', 599), (4, '羽绒服', 'fs', 1299), (5, '咖啡机', 'jd', 1599);
        INSERT INTO orders VALUES
            (1, 1, '2024-05-01'), (2, 2, '2024-05-10'), (3, 3, '2024-06-01'),
            (4, 1, '2024-06-15'), (5, 4, '2024-07-01');
        INSERT INTO order_items VALUES
            (1, 1, 1, 1), (2, 1, 3, 2), (3, 2, 2, 1),
            (4, 3, 4, 1), (5, 3, 5, 1), (6, 4, 1, 1), (7, 5, 3, 3);
        """
    )

    # ===== 24 张相似干扰表（字段不同但名字高度相似，让 LLM 混淆）=====
    similar_tables = {
        "product_info": "info_id INTEGER, product_name TEXT, description TEXT",
        "product_list": "list_id INTEGER, item_name TEXT, note TEXT",
        "product_data": "data_id INTEGER, raw_text TEXT, source TEXT",
        "product_catalog": "catalog_id INTEGER, title TEXT, sku TEXT",
        "product_detail": "detail_id INTEGER, spec TEXT, image_url TEXT",
        "product_v2": "v2_id INTEGER, name_v2 TEXT, price_v2 REAL",
        "product_snapshot": "snap_id INTEGER, snapshot_date TEXT, content TEXT",
        "sales_record": "record_id INTEGER, region TEXT, amount REAL",
        "sales_log": "log_id INTEGER, operator TEXT, action TEXT",
        "sales_data": "data_id INTEGER, metric TEXT, value REAL",
        "sales_report": "report_id INTEGER, period TEXT, summary TEXT",
        "sales_summary": "summary_id INTEGER, total REAL, avg_amount REAL",
        "sales_2024": "s24_id INTEGER, month TEXT, revenue REAL",
        "customer_info": "info_id INTEGER, full_name TEXT, email TEXT",
        "customer_detail": "detail_id INTEGER, address TEXT, level TEXT",
        "customer_backup": "backup_id INTEGER, cust_name TEXT, phone TEXT",
        "customer_v2": "v2_id INTEGER, name_v2 TEXT, city_v2 TEXT",
        "customer_profile": "profile_id INTEGER, tags TEXT, score REAL",
        "order_log": "log_id INTEGER, order_ref TEXT, op_time TEXT",
        "order_detail": "detail_id INTEGER, item_desc TEXT, amount REAL",
        "order_backup": "backup_id INTEGER, order_data TEXT, backup_at TEXT",
        "order_history": "history_id INTEGER, order_ref TEXT, note TEXT",
        "order_snapshot": "snap_id INTEGER, snap_time TEXT, payload TEXT",
        "order_notes": "note_id INTEGER, content TEXT, created_at TEXT",
    }
    for table, cols in similar_tables.items():
        cur.execute(f"CREATE TABLE {table} ({cols})")
        cur.execute(f"INSERT INTO {table} VALUES (1, 'sample', '2024-01-01')")

    conn.commit()
    conn.close()
    print(f"极困难库已创建：{DB_PATH}（{4 + len(similar_tables)} 张表）")


if __name__ == "__main__":
    create_very_hard_db()
