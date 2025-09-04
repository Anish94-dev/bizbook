from django.core.cache import cache
from time import time

DEFAULT_LIMITS = {
    'like': (30, 60),        # 30 likes per 60 seconds
    'follow': (20, 60),      # 20 follows per minute
    'comment': (15, 60),     # 15 comments per minute
    'share': (25, 60),       # 25 shares per minute
}


def rate_limited(user_id: str, action: str, limit_tuple=None) -> bool:
    """Return True if rate limit exceeded for (user, action)."""
    if not limit_tuple:
        limit_tuple = DEFAULT_LIMITS.get(action, (60, 60))
    limit, window = limit_tuple
    key = f"rl:{action}:{user_id}"
    data = cache.get(key)
    now = time()
    if not data:
        cache.set(key, {'count': 1, 'start': now}, timeout=window)
        return False
    count = data['count']
    start = data['start']
    if now - start > window:
        cache.set(key, {'count': 1, 'start': now}, timeout=window)
        return False
    if count >= limit:
        return True
    data['count'] = count + 1
    cache.set(key, data, timeout=int(window - (now - start)))
    return False
