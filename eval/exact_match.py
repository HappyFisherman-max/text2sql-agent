"""精确匹配（Exact Match）：SQL 字符串规范化后精确比较。

这是比执行准确率更严格的指标（SQL 写法不同但结果相同也会判错）。
Spider 官方用的是组件匹配（component matching），这里用简化的
字符串规范化（lower + 去多余空格 + 去末尾分号）作为近似。
"""
import re


def normalize(sql: str) -> str:
    """规范化 SQL：去末尾分号、压缩空白、统一小写。"""
    sql = sql.strip().rstrip(";").strip()
    sql = re.sub(r"\s+", " ", sql)
    return sql.lower()


def exact_match(generated_sql: str, gold_sql: str) -> bool:
    """两个 SQL 规范化后是否完全一致。"""
    return normalize(generated_sql) == normalize(gold_sql)
