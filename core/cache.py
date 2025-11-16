"""Multi-layer caching system for ultra-high performance.

Features:
- L1: In-memory LRU cache (sub-microsecond)
- L2: Redis distributed cache (sub-millisecond)
- L3: Database (milliseconds)
- Automatic cache invalidation
- Cache warming
- Hit rate tracking
"""

from typing import Any, Callable, Optional, Union
from functools import wraps, lru_cache
import hashlib
import json
import pickle
import logging
from datetime import datetime, timedelta

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logger = logging.getLogger(__name__)


class CacheStats:
    """Track cache performance metrics."""

    def __init__(self):
        self.hits = {'l1': 0, 'l2': 0, 'l3': 0}
        self.misses = 0
        self.total_requests = 0

    def record_hit(self, layer: str):
        """Record cache hit."""
        self.hits[layer] += 1
        self.total_requests += 1

    def record_miss(self):
        """Record cache miss."""
        self.misses += 1
        self.total_requests += 1

    def get_hit_rate(self) -> float:
        """Calculate overall hit rate."""
        if self.total_requests == 0:
            return 0.0
        total_hits = sum(self.hits.values())
        return total_hits / self.total_requests

    def get_stats(self) -> dict:
        """Get detailed statistics."""
        return {
            'total_requests': self.total_requests,
            'hits': self.hits,
            'misses': self.misses,
            'hit_rate': self.get_hit_rate(),
            'l1_hit_rate': self.hits['l1'] / max(self.total_requests, 1),
            'l2_hit_rate': self.hits['l2'] / max(self.total_requests, 1)
        }


class MultiLayerCache:
    """
    Three-layer caching system:
    L1: In-memory (fastest, smallest)
    L2: Redis (fast, distributed)
    L3: Database (slowest, most reliable)
    """

    def __init__(
        self,
        redis_client: Optional[Any] = None,
        l1_size: int = 1000,
        default_ttl: int = 300
    ):
        """
        Initialize multi-layer cache.

        Args:
            redis_client: Redis client instance
            l1_size: Maximum L1 cache size
            default_ttl: Default TTL in seconds
        """
        self.l1_cache = {}  # In-memory cache
        self.l1_size = l1_size
        self.default_ttl = default_ttl
        self.stats = CacheStats()

        # Redis L2 cache
        self.redis = redis_client if REDIS_AVAILABLE else None
        if not self.redis and REDIS_AVAILABLE:
            try:
                self.redis = redis.Redis(
                    host='localhost',
                    port=6379,
                    decode_responses=False  # Use binary for pickle
                )
                self.redis.ping()
                logger.info("Redis L2 cache connected")
            except Exception as e:
                logger.warning(f"Redis unavailable: {e}")
                self.redis = None

    def _generate_key(self, key: str, namespace: str = 'default') -> str:
        """Generate cache key with namespace."""
        return f"fai_farm:{namespace}:{key}"

    def _serialize(self, value: Any) -> bytes:
        """Serialize value for caching."""
        return pickle.dumps(value)

    def _deserialize(self, data: bytes) -> Any:
        """Deserialize cached value."""
        return pickle.loads(data)

    def get(
        self,
        key: str,
        fetch_fn: Optional[Callable] = None,
        ttl: Optional[int] = None,
        namespace: str = 'default'
    ) -> Optional[Any]:
        """
        Get value from cache with fallback chain.

        Args:
            key: Cache key
            fetch_fn: Function to fetch value if not in cache
            ttl: Time to live in seconds
            namespace: Cache namespace

        Returns:
            Cached or fetched value
        """
        cache_key = self._generate_key(key, namespace)
        ttl = ttl or self.default_ttl

        # L1: In-memory cache (fastest)
        if cache_key in self.l1_cache:
            value, expires_at = self.l1_cache[cache_key]
            if datetime.now() < expires_at:
                self.stats.record_hit('l1')
                return value
            else:
                del self.l1_cache[cache_key]

        # L2: Redis cache (fast, distributed)
        if self.redis:
            try:
                data = self.redis.get(cache_key)
                if data:
                    value = self._deserialize(data)
                    # Populate L1
                    self._set_l1(cache_key, value, ttl)
                    self.stats.record_hit('l2')
                    return value
            except Exception as e:
                logger.warning(f"Redis get failed: {e}")

        # L3: Fetch from source (database, API, etc.)
        if fetch_fn:
            value = fetch_fn()
            if value is not None:
                self.set(key, value, ttl, namespace)
                self.stats.record_hit('l3')
                return value

        self.stats.record_miss()
        return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        namespace: str = 'default'
    ) -> bool:
        """
        Set value in all cache layers.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds
            namespace: Cache namespace

        Returns:
            True if successful
        """
        cache_key = self._generate_key(key, namespace)
        ttl = ttl or self.default_ttl

        # Set in L1
        self._set_l1(cache_key, value, ttl)

        # Set in L2 (Redis)
        if self.redis:
            try:
                data = self._serialize(value)
                self.redis.setex(cache_key, ttl, data)
                return True
            except Exception as e:
                logger.error(f"Redis set failed: {e}")
                return False

        return True

    def _set_l1(self, key: str, value: Any, ttl: int):
        """Set value in L1 cache with LRU eviction."""
        # LRU eviction
        if len(self.l1_cache) >= self.l1_size:
            # Remove oldest entry
            oldest_key = min(
                self.l1_cache.keys(),
                key=lambda k: self.l1_cache[k][1]
            )
            del self.l1_cache[oldest_key]

        expires_at = datetime.now() + timedelta(seconds=ttl)
        self.l1_cache[key] = (value, expires_at)

    def delete(self, key: str, namespace: str = 'default') -> bool:
        """
        Delete from all cache layers.

        Args:
            key: Cache key
            namespace: Cache namespace

        Returns:
            True if deleted
        """
        cache_key = self._generate_key(key, namespace)

        # Delete from L1
        if cache_key in self.l1_cache:
            del self.l1_cache[cache_key]

        # Delete from L2
        if self.redis:
            try:
                self.redis.delete(cache_key)
            except Exception as e:
                logger.error(f"Redis delete failed: {e}")

        return True

    def invalidate_pattern(self, pattern: str, namespace: str = 'default'):
        """
        Invalidate all keys matching pattern.

        Args:
            pattern: Pattern to match (supports wildcards)
            namespace: Cache namespace
        """
        full_pattern = self._generate_key(pattern, namespace)

        # L1: Simple pattern matching
        keys_to_delete = [
            k for k in self.l1_cache.keys()
            if self._matches_pattern(k, full_pattern)
        ]
        for key in keys_to_delete:
            del self.l1_cache[key]

        # L2: Redis pattern matching
        if self.redis:
            try:
                for key in self.redis.scan_iter(match=full_pattern):
                    self.redis.delete(key)
            except Exception as e:
                logger.error(f"Redis pattern delete failed: {e}")

    def _matches_pattern(self, key: str, pattern: str) -> bool:
        """Check if key matches pattern."""
        import re
        regex_pattern = pattern.replace('*', '.*')
        return bool(re.match(regex_pattern, key))

    def warm(self, keys: list, fetch_fn: Callable, namespace: str = 'default'):
        """
        Warm cache with pre-fetched data.

        Args:
            keys: List of keys to warm
            fetch_fn: Function to fetch values (takes key as argument)
            namespace: Cache namespace
        """
        logger.info(f"Warming cache for {len(keys)} keys")
        for key in keys:
            try:
                value = fetch_fn(key)
                if value:
                    self.set(key, value, namespace=namespace)
            except Exception as e:
                logger.error(f"Cache warming failed for key {key}: {e}")

    def get_stats(self) -> dict:
        """Get cache statistics."""
        return self.stats.get_stats()

    def clear_all(self):
        """Clear all caches (use with caution!)."""
        self.l1_cache.clear()
        if self.redis:
            try:
                # Only clear fai_farm keys
                for key in self.redis.scan_iter(match='fai_farm:*'):
                    self.redis.delete(key)
            except Exception as e:
                logger.error(f"Redis clear failed: {e}")


# Global cache instance
_cache_instance: Optional[MultiLayerCache] = None


def get_cache() -> MultiLayerCache:
    """Get or create global cache instance."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = MultiLayerCache()
    return _cache_instance


def cached(
    ttl: int = 300,
    namespace: str = 'default',
    key_fn: Optional[Callable] = None
):
    """
    Decorator for caching function results.

    Args:
        ttl: Time to live in seconds
        namespace: Cache namespace
        key_fn: Custom function to generate cache key

    Example:
        @cached(ttl=600, namespace='simulations')
        def get_simulation(sim_id):
            return db.query(Simulation).get(sim_id)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = get_cache()

            # Generate cache key
            if key_fn:
                cache_key = key_fn(*args, **kwargs)
            else:
                # Default: use function name + arguments
                key_parts = [func.__name__]
                key_parts.extend(str(arg) for arg in args)
                key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
                cache_key = hashlib.md5(
                    ':'.join(key_parts).encode()
                ).hexdigest()

            # Try to get from cache
            result = cache.get(cache_key, namespace=namespace)

            if result is None:
                # Cache miss - execute function
                result = func(*args, **kwargs)
                # Store in cache
                cache.set(cache_key, result, ttl, namespace)

            return result

        # Add cache control methods
        wrapper.cache_clear = lambda: get_cache().invalidate_pattern(
            f"{func.__name__}:*",
            namespace
        )

        return wrapper
    return decorator


# Specialized caching decorators

def cache_simulation(ttl: int = 600):
    """Cache simulation data."""
    return cached(ttl=ttl, namespace='simulations', key_fn=lambda sim_id: str(sim_id))


def cache_metrics(ttl: int = 60):
    """Cache metrics data (shorter TTL for fresher data)."""
    return cached(ttl=ttl, namespace='metrics')


def cache_agent_status(ttl: int = 30):
    """Cache agent status (very short TTL for real-time data)."""
    return cached(ttl=ttl, namespace='agents')
