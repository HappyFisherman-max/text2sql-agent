"""造多表库（20 张表：4 张订单相关 + 16 张无关干扰表）。

用于 Schema Linking 消融实验——在表多时，检索「只给相关 4 张」对比
「全塞 20 张」，才能体现 Schema Linking 的价值（准确率 + token）。
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "multi_db.db"


def create_multi_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # ===== 4 张订单相关表（与 demo.db 同结构同数据）=====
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
    cur.executescript(
        """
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
    )

    # ===== 16 张无关干扰表（模拟真实企业库的日志/配置/审计表）=====
    noise_tables = {
        "log_login": "user_id INTEGER, login_time TEXT, ip TEXT",
        "log_payment": "pay_id INTEGER, amount REAL, pay_time TEXT",
        "log_click": "click_id INTEGER, page TEXT, click_time TEXT",
        "log_search": "search_id INTEGER, keyword TEXT, search_time TEXT",
        "config_system": "cfg_id INTEGER, cfg_key TEXT, cfg_value TEXT",
        "config_email": "email_id INTEGER, host TEXT, port INTEGER",
        "config_sms": "sms_id INTEGER, provider TEXT, template TEXT",
        "audit_trail": "audit_id INTEGER, action TEXT, operator TEXT",
        "session_log": "session_id INTEGER, token TEXT, expire_at TEXT",
        "cache_entry": "cache_id INTEGER, cache_key TEXT, cache_value TEXT",
        "tmp_import": "tmp_id INTEGER, file_name TEXT, status TEXT",
        "backup_orders": "backup_id INTEGER, order_data TEXT, backup_at TEXT",
        "archive_2023": "archive_id INTEGER, record TEXT, archived_at TEXT",
        "user_roles": "role_id INTEGER, role_name TEXT, level INTEGER",
        "permissions": "perm_id INTEGER, perm_name TEXT, module TEXT",
        "notifications": "notice_id INTEGER, title TEXT, content TEXT",
    }
    for table, cols in noise_tables.items():
        cur.execute(f"CREATE TABLE {table} ({cols})")
        cur.execute(f"INSERT INTO {table} VALUES (1, 'sample', '2024-01-01')")

    conn.commit()
    conn.close()
    print(f"多表库已创建：{DB_PATH}（{4 + len(noise_tables)} 张表）")


if __name__ == "__main__":
    create_multi_db()
