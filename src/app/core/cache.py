"""缓存：Redis 优先，连接失败自动降级进程内存（同接口，切 Redis 零改动）。"""
import json
import threading
import time

from app.core.config import settings

try:
    import redis as redis_lib
except ImportError:  # pragma: no cover
    redis_lib = None

_memory: dict[str, tuple[float, str]] = {}
_lock = threading.Lock()


class Cache:
    def __init__(self) -> None:
        self._redis = None
        if redis_lib is not None:
            try:
                self._redis = redis_lib.Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1)
                self._redis.ping()
            except Exception:
                self._redis = None

    @property
    def backend(self) -> str:
        return "redis" if self._redis else "memory"

    def get(self, key: str):
        if self._redis:
            v = self._redis.get(key)
            return json.loads(v) if v is not None else None
        with _lock:
            item = _memory.get(key)
            if not item or item[0] < time.time():
                _memory.pop(key, None)
                return None
            return json.loads(item[1])

    def set(self, key: str, value, ttl: int) -> None:
        raw = json.dumps(value, ensure_ascii=False, default=str)
        if self._redis:
            self._redis.setex(key, ttl, raw)
        else:
            with _lock:
                _memory[key] = (time.time() + ttl, raw)

    def delete_prefix(self, prefix: str) -> None:
        if self._redis:
            for k in self._redis.scan_iter(f"{prefix}*"):
                self._redis.delete(k)
        else:
            with _lock:
                for k in [k for k in _memory if k.startswith(prefix)]:
                    _memory.pop(k, None)


cache = Cache()
