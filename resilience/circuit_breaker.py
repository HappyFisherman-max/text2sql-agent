"""熔断器：连续失败达到阈值后熔断，冷却期结束后半开探测。

状态机：
    closed（正常） → 连续失败 N 次 → open（熔断，直接拒绝）
    open → 冷却时间到 → half_open（半开，放行一次探测）
    half_open → 成功 → closed；失败 → 回到 open
"""
import time


class CircuitOpenError(Exception):
    """熔断期间调用会抛出的异常。"""


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, cooldown: float = 30.0):
        self.failure_threshold = failure_threshold
        self.cooldown = cooldown
        self._failures = 0
        self._state = "closed"
        self._opened_at = 0.0

    @property
    def state(self) -> str:
        return self._state

    def call(self, func, *args, **kwargs):
        """执行 func，熔断期间直接拒绝。"""
        if self._state == "open":
            if time.time() - self._opened_at < self.cooldown:
                raise CircuitOpenError("熔断中，请稍后重试")
            self._state = "half_open"

        try:
            result = func(*args, **kwargs)
        except Exception as e:  # noqa: BLE001
            self._failures += 1
            if self._state == "half_open" or self._failures >= self.failure_threshold:
                self._state = "open"
                self._opened_at = time.time()
            raise e

        # 成功：复位
        self._failures = 0
        if self._state == "half_open":
            self._state = "closed"
        return result
