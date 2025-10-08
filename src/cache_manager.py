#!/usr/bin/env python3
"""
Cache Manager for the Text2SQL Analytics System.

This module provides comprehensive caching functionality including:
- Redis-based query result caching
- Cache invalidation strategies
- Performance metrics and monitoring
- Cache statistics and analytics

Key Features:
- Intelligent cache key generation
- TTL-based expiration with configurable policies
- Cache hit/miss statistics
- Memory usage monitoring
- Cache warming and preloading
- Distributed caching support

Author: Text2SQL Development Team
Version: 1.0.0
"""

import json
import hashlib
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict

# Optional Redis import
try:
    import redis
    from redis.exceptions import RedisError, ConnectionError as RedisConnectionError
    REDIS_AVAILABLE = True
    RedisType = redis.Redis  # Type hint for Redis client
except ImportError:
    REDIS_AVAILABLE = False
    redis = None
    RedisError = Exception
    RedisConnectionError = Exception
    RedisType = Any  # Fallback type hint

from config import get_logger, get_config


class CacheError(Exception):
    """Custom exception for cache-related errors."""
    pass


@dataclass
class CacheStats:
    """Cache statistics data structure."""
    hits: int = 0
    misses: int = 0
    total_requests: int = 0
    cache_size: int = 0
    memory_usage: int = 0
    hit_rate: float = 0.0
    last_reset: str = ""


@dataclass
class CacheEntry:
    """Cache entry data structure."""
    key: str
    value: Any
    created_at: str
    expires_at: str
    access_count: int = 0
    last_accessed: str = ""
    ttl: int = 3600


class CacheManager:
    """
    Advanced cache manager with Redis backend and intelligent caching strategies.
    
    This class provides:
    - Redis-based distributed caching
    - Intelligent cache key generation
    - TTL-based expiration policies
    - Cache statistics and monitoring
    - Memory usage tracking
    - Cache warming capabilities
    """
    
    def __init__(self, redis_url: Optional[str] = None, default_ttl: int = 3600):
        """
        Initialize the cache manager.
        
        Args:
            redis_url: Redis connection URL. If None, uses config or defaults to localhost
            default_ttl: Default time-to-live in seconds (default: 1 hour)
        """
        self.logger = get_logger()
        self.config = get_config()
        self.default_ttl = default_ttl
        self.stats = CacheStats()
        self.stats.last_reset = datetime.now().isoformat()
        
        # Initialize Redis connection
        self.redis_client = None  # type: Optional[Any]
        self.cache_enabled = False
        
        if REDIS_AVAILABLE:
            try:
                # Use provided URL or get from config
                if redis_url is None:
                    redis_url = self.config.redis_url or "redis://localhost:6379/0"
                
                # Parse Redis URL
                if redis is not None:
                    self.redis_client = redis.from_url(
                        redis_url,
                        decode_responses=True,
                        socket_connect_timeout=5,
                        socket_timeout=5,
                        retry_on_timeout=True,
                        health_check_interval=30
                    )
                    
                    # Test connection
                    self.redis_client.ping()
                    self.cache_enabled = True
                    self.logger.info("Redis cache manager initialized successfully")
                
            except (RedisError, RedisConnectionError) as e:
                self.logger.warning(f"Redis cache not available: {e}")
                self.cache_enabled = False
                self.redis_client = None
        else:
            self.logger.warning("Redis not available - caching disabled")
            self.cache_enabled = False
    
    def _generate_cache_key(self, question: str, context: Optional[Dict[str, Any]] = None) -> str:
        """
        Generate a cache key for a question and optional context.
        
        Args:
            question: The natural language question
            context: Optional context dictionary (e.g., user_id, session_id)
            
        Returns:
            str: Generated cache key
        """
        # Create a hash of the question and context
        key_data = {
            "question": question.strip().lower(),
            "context": context or {}
        }
        
        # Generate MD5 hash
        key_string = json.dumps(key_data, sort_keys=True)
        key_hash = hashlib.md5(key_string.encode()).hexdigest()
        
        return f"text2sql:query:{key_hash}"
    
    def _serialize_value(self, value: Any) -> str:
        """
        Serialize a value for storage in cache.
        
        Args:
            value: Value to serialize
            
        Returns:
            str: Serialized value
        """
        try:
            return json.dumps(value, default=str)
        except (TypeError, ValueError) as e:
            self.logger.error(f"Failed to serialize cache value: {e}")
            raise CacheError(f"Serialization failed: {e}")
    
    def _deserialize_value(self, value: str) -> Any:
        """
        Deserialize a value from cache.
        
        Args:
            value: Serialized value string
            
        Returns:
            Any: Deserialized value
        """
        try:
            return json.loads(value)
        except (TypeError, ValueError) as e:
            self.logger.error(f"Failed to deserialize cache value: {e}")
            raise CacheError(f"Deserialization failed: {e}")
    
    def get(self, question: str, context: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Get a cached result for a question.
        
        Args:
            question: The natural language question
            context: Optional context dictionary
            
        Returns:
            Optional[Dict[str, Any]]: Cached result or None if not found
        """
        if not self.cache_enabled or self.redis_client is None:
            return None
        
        try:
            cache_key = self._generate_cache_key(question, context)
            
            # Get from Redis
            cached_data = self.redis_client.get(cache_key)
            
            if cached_data is None:
                self.stats.misses += 1
                self.stats.total_requests += 1
                self.logger.debug(f"Cache miss for question: {question[:50]}...")
                return None
            
            # Deserialize and update access info
            cache_entry = self._deserialize_value(str(cached_data))
            
            # Extract the actual result from the cache entry
            result = cache_entry.get('value') if isinstance(cache_entry, dict) else None
            
            if result is None:
                self.logger.warning(f"Invalid cache entry format for question: {question[:50]}...")
                return None
            
            # Update access statistics
            self.stats.hits += 1
            self.stats.total_requests += 1
            self.stats.hit_rate = self.stats.hits / self.stats.total_requests if self.stats.total_requests > 0 else 0
            
            # Update access count in cache
            self._update_access_info(cache_key)
            
            self.logger.debug(f"Cache hit for question: {question[:50]}...")
            return result
            
        except (RedisError, CacheError) as e:
            self.logger.error(f"Cache get error: {e}")
            return None
    
    def set(self, question: str, result: Dict[str, Any], ttl: Optional[int] = None, 
            context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Cache a result for a question.
        
        Args:
            question: The natural language question
            result: The result to cache
            ttl: Time-to-live in seconds (uses default if None)
            context: Optional context dictionary
            
        Returns:
            bool: True if successfully cached, False otherwise
        """
        if not self.cache_enabled or self.redis_client is None:
            return False
        
        try:
            cache_key = self._generate_cache_key(question, context)
            ttl = ttl or self.default_ttl
            
            # Add cache metadata
            cache_entry = CacheEntry(
                key=cache_key,
                value=result,
                created_at=datetime.now().isoformat(),
                expires_at=(datetime.now() + timedelta(seconds=ttl)).isoformat(),
                ttl=ttl
            )
            
            # Serialize and store
            serialized_value = self._serialize_value(asdict(cache_entry))
            
            # Store in Redis with TTL
            self.redis_client.setex(cache_key, ttl, serialized_value)
            
            # Update cache size
            self.stats.cache_size += 1
            
            self.logger.debug(f"Cached result for question: {question[:50]}... (TTL: {ttl}s)")
            return True
            
        except (RedisError, CacheError) as e:
            self.logger.error(f"Cache set error: {e}")
            return False
    
    def _update_access_info(self, cache_key: str) -> None:
        """Update access information for a cache entry."""
        if not self.cache_enabled or self.redis_client is None:
            return
            
        try:
            # Get current entry
            cached_data = self.redis_client.get(cache_key)
            if cached_data:
                entry_data = self._deserialize_value(str(cached_data))
                entry = CacheEntry(**entry_data)
                
                # Update access info
                entry.access_count += 1
                entry.last_accessed = datetime.now().isoformat()
                
                # Store back with same TTL
                remaining_ttl = self.redis_client.ttl(cache_key)
                if isinstance(remaining_ttl, int) and remaining_ttl > 0:
                    serialized_value = self._serialize_value(asdict(entry))
                    self.redis_client.setex(cache_key, remaining_ttl, serialized_value)
                    
        except (RedisError, CacheError) as e:
            self.logger.debug(f"Failed to update access info: {e}")
    
    def delete(self, question: str, context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Delete a cached result.
        
        Args:
            question: The natural language question
            context: Optional context dictionary
            
        Returns:
            bool: True if successfully deleted, False otherwise
        """
        if not self.cache_enabled or self.redis_client is None:
            return False
        
        try:
            cache_key = self._generate_cache_key(question, context)
            deleted = self.redis_client.delete(cache_key)
            
            if deleted:
                self.stats.cache_size = max(0, self.stats.cache_size - 1)
                self.logger.debug(f"Deleted cache entry for question: {question[:50]}...")
            
            return bool(deleted)
            
        except RedisError as e:
            self.logger.error(f"Cache delete error: {e}")
            return False
    
    def clear(self, pattern: str = "text2sql:*") -> int:
        """
        Clear cache entries matching a pattern.
        
        Args:
            pattern: Redis key pattern to match
            
        Returns:
            int: Number of keys deleted
        """
        if not self.cache_enabled or self.redis_client is None:
            return 0
        
        try:
            keys = self.redis_client.keys(pattern)
            if keys and isinstance(keys, list):
                deleted = self.redis_client.delete(*keys)
                if isinstance(deleted, int):
                    self.stats.cache_size = max(0, self.stats.cache_size - deleted)
                    self.logger.info(f"Cleared {deleted} cache entries matching pattern: {pattern}")
                    return deleted
            return 0
            
        except RedisError as e:
            self.logger.error(f"Cache clear error: {e}")
            return 0
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.
        
        Returns:
            Dict[str, Any]: Cache statistics
        """
        stats_dict = asdict(self.stats)
        
        if self.cache_enabled and self.redis_client is not None:
            try:
                # Get Redis info
                info = self.redis_client.info()
                if isinstance(info, dict):
                    stats_dict.update({
                        "redis_memory_usage": info.get("used_memory_human", "0B"),
                        "redis_connected_clients": info.get("connected_clients", 0),
                        "redis_uptime": info.get("uptime_in_seconds", 0),
                        "redis_keyspace_hits": info.get("keyspace_hits", 0),
                        "redis_keyspace_misses": info.get("keyspace_misses", 0),
                    })
            except RedisError as e:
                self.logger.debug(f"Failed to get Redis info: {e}")
        
        return stats_dict
    
    def reset_stats(self) -> None:
        """Reset cache statistics."""
        self.stats = CacheStats()
        self.stats.last_reset = datetime.now().isoformat()
        self.logger.info("Cache statistics reset")
    
    def warm_cache(self, questions: List[str], context: Optional[Dict[str, Any]] = None) -> Dict[str, bool]:
        """
        Warm the cache with a list of questions.
        
        Args:
            questions: List of questions to pre-cache
            context: Optional context dictionary
            
        Returns:
            Dict[str, bool]: Results of cache warming for each question
        """
        results = {}
        
        for question in questions:
            # Check if already cached
            if self.get(question, context) is not None:
                results[question] = True
                continue
            
            # For cache warming, we would typically execute the query
            # and cache the result, but that requires the Text2SQL engine
            # This is a placeholder for the actual implementation
            results[question] = False
        
        self.logger.info(f"Cache warming completed: {sum(results.values())}/{len(questions)} questions cached")
        return results
    
    def get_cache_entries(self, pattern: str = "text2sql:*", limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get cache entries matching a pattern.
        
        Args:
            pattern: Redis key pattern to match
            limit: Maximum number of entries to return
            
        Returns:
            List[Dict[str, Any]]: List of cache entries
        """
        if not self.cache_enabled or self.redis_client is None:
            return []
        
        try:
            keys = self.redis_client.keys(pattern)
            if not isinstance(keys, list):
                return []
                
            limited_keys = keys[:limit]
            entries = []
            
            for key in limited_keys:
                cached_data = self.redis_client.get(key)
                if cached_data:
                    entry_data = self._deserialize_value(str(cached_data))
                    entries.append(entry_data)
            
            return entries
            
        except RedisError as e:
            self.logger.error(f"Failed to get cache entries: {e}")
            return []
    
    def is_healthy(self) -> bool:
        """
        Check if the cache system is healthy.
        
        Returns:
            bool: True if cache is healthy, False otherwise
        """
        if not self.cache_enabled or self.redis_client is None:
            return False
        
        try:
            self.redis_client.ping()
            return True
        except RedisError:
            return False
    
    def close(self) -> None:
        """Close cache connections and cleanup resources."""
        if self.redis_client:
            try:
                self.redis_client.close()
                self.logger.info("Cache manager closed")
            except RedisError as e:
                self.logger.error(f"Error closing cache manager: {e}")


# Global cache manager instance
_cache_manager: Optional[CacheManager] = None


def get_cache_manager() -> CacheManager:
    """
    Get the global cache manager instance.
    
    Returns:
        CacheManager: Global cache manager instance
    """
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager()
    return _cache_manager


def close_cache_manager() -> None:
    """Close the global cache manager and cleanup resources."""
    global _cache_manager
    if _cache_manager is not None:
        _cache_manager.close()
        _cache_manager = None


def main() -> None:
    """Test the cache manager functionality."""
    logger = get_logger()
    logger.info("Testing cache manager...")
    
    cache_manager = None
    try:
        cache_manager = CacheManager()
        
        # Test basic operations
        test_question = "How many customers are there?"
        test_result = {
            "success": True,
            "data": [{"count": 91}],
            "sql": "SELECT COUNT(*) FROM customers",
            "rows": 1,
            "execution_time": 0.123,
            "cached": False
        }
        
        # Test set
        if cache_manager.set(test_question, test_result, ttl=60):
            logger.info("✅ Cache set successful")
        else:
            logger.info("❌ Cache set failed")
        
        # Test get
        cached_result = cache_manager.get(test_question)
        if cached_result:
            logger.info("✅ Cache get successful")
            logger.info(f"   Cached data: {cached_result}")
        else:
            logger.info("❌ Cache get failed")
        
        # Test stats
        stats = cache_manager.get_stats()
        logger.info(f"✅ Cache stats: {stats}")
        
        # Test health
        if cache_manager.is_healthy():
            logger.info("✅ Cache is healthy")
        else:
            logger.info("❌ Cache is not healthy")
        
        # Test cache warming
        test_questions = [
            "How many products are there?",
            "What are the top 5 categories?",
            "Which customers are from Germany?"
        ]
        warm_results = cache_manager.warm_cache(test_questions)
        logger.info(f"✅ Cache warming results: {warm_results}")
        
        # Test cache entries
        entries = cache_manager.get_cache_entries(limit=5)
        logger.info(f"✅ Found {len(entries)} cache entries")
        
        logger.info("Cache manager test completed successfully")
        
    except Exception as e:
        logger.error(f"Cache manager test failed: {e}")
    finally:
        if cache_manager is not None:
            cache_manager.close()


if __name__ == "__main__":
    main()
