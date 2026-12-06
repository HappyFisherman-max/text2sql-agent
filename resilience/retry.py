"""重试 + 指数退避。

用于 LLM 调用、外部服务调用：失败后按 1s → 2s → 4s → 8s（封顶）重试，
避免瞬时故障直接导致整个 agent 失败，也避免打爆上游服务。
"""
import functools
import time


def retry(max_attempts: int = 3, base_delay: float = 1.0, max_delay: float = 8.0,
          exceptions: tuple = (Exception,), sleep_func=time.sleep):
    """装饰器：失败时指数退避重试。

    参数:
        max_attempts: 最大尝试次数（含首次）
        base_delay: 首次重试前的等待秒数
        max_delay: 等待上限（封顶）
        exceptions: 捕获并重试的异常类型
        sleep_func: 便于测试注入（可传 lambda _: None）
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            delay = base_delay
            last_exc = None
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:  # noqa: BLE001
                    last_exc = e
                    if attempt == max_attempts - 1:
                        break
                    sleep_func(delay)
                    delay = min(delay * 2, max_delay)
            raise last_exc
        return wrapper
    return decorator
