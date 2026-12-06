"""降级链：按顺序尝试多个方案，失败降级到下一个。

思想：主力方案失败 → 降级到备选方案 → 全部失败才抛异常。
典型用法：
    result, used = with_fallback(primary, fallback1, fallback2)
"""


class FallbackError(Exception):
    """降级链所有方案都失败时抛出。"""


def with_fallback(*funcs):
    """依次尝试 funcs，返回第一个成功的 (result, func_name)。

    funcs 是零参数可调用对象。全部失败抛 FallbackError。
    """
    errors = []
    for func in funcs:
        try:
            return func(), func.__name__
        except Exception as e:  # noqa: BLE001
            errors.append(f"{func.__name__}: {type(e).__name__}: {e}")
    raise FallbackError("降级链全部失败 → " + "；".join(errors))
