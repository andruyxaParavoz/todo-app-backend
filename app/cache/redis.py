import logging
from collections.abc import Callable

from pydantic import TypeAdapter, ValidationError
from redis import Redis
from redis.exceptions import RedisError, WatchError


logger = logging.getLogger(__name__)


class RedisCacheBackend:
    def __init__(self, redis_url: str, cache_ttl_seconds: int | None = None):
        self.redis = Redis.from_url(redis_url, decode_responses=True, socket_timeout=1)
        self.cache_ttl_seconds = cache_ttl_seconds

    def get_or_load[T](self, key: str, schema: TypeAdapter[T], load: Callable[[], T]) -> T:
        with self.redis.pipeline() as transaction:
            try:
                transaction.watch(key)
                cached_value = transaction.get(key)
            except RedisError as error:
                logger.warning("Redis cache read failed: %s", error)
                return load()

            if cached_value:
                try:
                    return schema.validate_json(cached_value)
                except ValidationError:
                    logger.warning("Ignoring invalid Redis cache value for %s", key)

            value = load()
            try:
                transaction.multi()
                transaction.set(key, schema.dump_json(value), ex=self.cache_ttl_seconds)
                transaction.execute()
            except WatchError:
                # Another request changed the cache while the database was being read.
                pass
            except RedisError as error:
                logger.warning("Redis cache write failed: %s", error)
            return value

    def invalidate(self, key: str) -> None:
        try:
            # Writing a marker also invalidates a WATCH when the key was missing.
            self.redis.set(key, "", ex=self.cache_ttl_seconds)
        except RedisError as error:
            logger.warning("Redis cache invalidation failed: %s", error)
