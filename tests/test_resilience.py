"""容错模块 + Schema Linking 降级的测试（不依赖真实外部服务）。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from resilience.retry import retry  # noqa: E402
from resilience.circuit_breaker import CircuitBreaker, CircuitOpenError  # noqa: E402
from resilience.fallback import with_fallback, FallbackError  # noqa: E402


def test_retry_success_after_failures():
    calls = {"n": 0}

    @retry(max_attempts=3, base_delay=0, sleep_func=lambda _: None)
    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise ValueError("瞬时失败")
        return "ok"

    assert flaky() == "ok"
    assert calls["n"] == 3


def test_retry_exhausted():
    @retry(max_attempts=2, base_delay=0, sleep_func=lambda _: None)
    def always_fail():
        raise ValueError("永远失败")

    with pytest.raises(ValueError):
        always_fail()


def test_circuit_breaker_opens():
    cb = CircuitBreaker(failure_threshold=2, cooldown=100)

    def fail():
        raise ValueError("down")

    for _ in range(2):
        with pytest.raises(ValueError):
            cb.call(fail)

    assert cb.state == "open"
    with pytest.raises(CircuitOpenError):
        cb.call(lambda: "ok")


def test_circuit_breaker_recovers(monkeypatch):
    now = [0.0]
    monkeypatch.setattr("resilience.circuit_breaker.time.time", lambda: now[0])

    cb = CircuitBreaker(failure_threshold=1, cooldown=10)

    with pytest.raises(ValueError):
        cb.call(lambda: (_ for _ in ()).throw(ValueError("down")))
    assert cb.state == "open"

    now[0] = 5  # 未过冷却期，仍熔断
    with pytest.raises(CircuitOpenError):
        cb.call(lambda: "ok")

    now[0] = 15  # 过了冷却期，半开探测成功
    assert cb.call(lambda: "ok") == "ok"
    assert cb.state == "closed"


def test_with_fallback():
    def primary():
        raise ValueError("primary down")

    def backup():
        return "backup result"

    result, used = with_fallback(primary, backup)
    assert result == "backup result"
    assert used == "backup"


def test_with_fallback_all_fail():
    with pytest.raises(FallbackError):
        with_fallback(
            lambda: (_ for _ in ()).throw(ValueError("a")),
            lambda: (_ for _ in ()).throw(RuntimeError("b")),
        )


def test_link_schema_qdrant_degraded(monkeypatch):
    """Qdrant 挂 → 降级为按规则列全表。"""
    from schema_linking import linker
    from schema_linking.linker import embedding, qdrant_search, neo4j_graph

    def boom(*a, **k):
        raise RuntimeError("Qdrant down")

    monkeypatch.setattr(embedding, "embed_query", boom)
    monkeypatch.setattr(qdrant_search, "search_tables", boom)
    monkeypatch.setattr(neo4j_graph, "find_join_path", lambda a, b: None)

    schema = {"orders": {}, "products": {}, "customers": {}}
    result = linker.link_schema("各品类销售额", schema, top_k=3)
    assert result["tables"] == ["orders", "products", "customers"]
    assert result["degraded"]  # 有降级记录


def test_link_schema_neo4j_degraded(monkeypatch):
    """Neo4j 挂 → 语义检索正常，但无 JOIN 路径。

    注意要用 ≥2 张表：只有 1 张表时结构路（找 JOIN 路径）不会触发，
    也就不会调用 find_join_path，无法验证降级。
    """
    from schema_linking import linker
    from schema_linking.linker import embedding, qdrant_search, neo4j_graph

    def boom(*a, **k):
        raise RuntimeError("Neo4j down")

    monkeypatch.setattr(embedding, "embed_query", lambda q: [0.1, 0.2])
    monkeypatch.setattr(qdrant_search, "search_tables",
                        lambda v, top_k=5: [
                            ("orders", {"score": 0.9, "columns": []}),
                            ("products", {"score": 0.8, "columns": []}),
                        ])
    monkeypatch.setattr(neo4j_graph, "find_join_path", boom)

    result = linker.link_schema(
        "各品类销售额", {"orders": {}, "products": {}}, top_k=5
    )
    assert result["tables"] == ["orders", "products"]
    assert result["join_paths"] == []
    assert any("图检索" in d for d in result["degraded"])
