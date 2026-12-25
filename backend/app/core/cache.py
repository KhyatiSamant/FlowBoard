import json
import uuid
from app.core.redis import get_redis


def cache_get(key: str):
    try:
        raw = get_redis().get(key)
        return json.loads(raw) if raw else None
    except Exception:
        return None


def cache_set(key: str, value, ttl: int = 60) -> None:
    try:
        get_redis().setex(key, ttl, json.dumps(value, default=str))
    except Exception:
        pass


def invalidate_org_cache(org_id: uuid.UUID) -> None:
    try:
        r = get_redis()
        keys = list(r.scan_iter(f"cache:{org_id}:*"))
        if keys:
            r.delete(*keys)
    except Exception:
        pass
