"""
Resource manager for lifecycle management and cleanup.

Provides:
- Resource tracking and limits
- TTL-based cleanup
- Memory management
- Connection pooling support
- Automatic garbage collection
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Set
import logging
import sys

logger = logging.getLogger(__name__)


@dataclass
class Resource:
    """Tracked resource."""
    resource_id: str
    resource_type: str
    data: Any
    created_at: datetime = field(default_factory=datetime.now)
    last_accessed: datetime = field(default_factory=datetime.now)
    ttl: Optional[float] = None  # Seconds
    size: int = 0  # Bytes
    metadata: dict = field(default_factory=dict)

    @property
    def is_expired(self) -> bool:
        """Check if resource is expired."""
        if self.ttl is None:
            return False
        elapsed = (datetime.now() - self.created_at).total_seconds()
        return elapsed > self.ttl

    @property
    def age(self) -> float:
        """Get resource age in seconds."""
        return (datetime.now() - self.created_at).total_seconds()


class ResourceManager:
    """Resource lifecycle manager.

    Features:
    - Resource tracking with TTL
    - Memory limits
    - Automatic cleanup
    - Resource pooling
    - Usage statistics
    """

    def __init__(
        self,
        max_memory_mb: int = 500,
        default_ttl: float = 3600.0,
        cleanup_interval: float = 60.0,
        enable_auto_cleanup: bool = True
    ):
        """Initialize resource manager.

        Args:
            max_memory_mb: Maximum memory usage in MB
            default_ttl: Default TTL in seconds
            cleanup_interval: Cleanup interval in seconds
            enable_auto_cleanup: Enable automatic cleanup
        """
        self.max_memory_bytes = max_memory_mb * 1024 * 1024
        self.default_ttl = default_ttl
        self.cleanup_interval = cleanup_interval
        self.enable_auto_cleanup = enable_auto_cleanup

        self.resources: Dict[str, Resource] = {}
        self.resource_types: Dict[str, Set[str]] = {}
        self.total_size = 0
        self.cleanup_task: Optional[asyncio.Task] = None
        self.lock = asyncio.Lock()

        # Statistics
        self.stats = {
            "total_created": 0,
            "total_released": 0,
            "total_expired": 0,
            "total_evicted": 0,
        }

    async def start(self) -> None:
        """Start resource manager."""
        if self.enable_auto_cleanup and not self.cleanup_task:
            self.cleanup_task = asyncio.create_task(self._cleanup_loop())
            logger.info("Resource manager started")

    async def stop(self) -> None:
        """Stop resource manager and cleanup."""
        if self.cleanup_task:
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass

        await self.cleanup_all()
        logger.info("Resource manager stopped")

    async def acquire(
        self,
        resource_id: str,
        resource_type: str,
        data: Any,
        ttl: Optional[float] = None,
        size: Optional[int] = None
    ) -> Resource:
        """Acquire/register a resource.

        Args:
            resource_id: Unique resource ID
            resource_type: Resource type
            data: Resource data
            ttl: Time to live in seconds
            size: Resource size in bytes

        Returns:
            Resource object

        Raises:
            RuntimeError: If memory limit exceeded
        """
        async with self.lock:
            # Calculate size if not provided
            if size is None:
                size = sys.getsizeof(data)

            # Check memory limit
            if self.total_size + size > self.max_memory_bytes:
                # Try cleanup first
                await self._cleanup_expired()
                if self.total_size + size > self.max_memory_bytes:
                    # Evict oldest resources
                    await self._evict_oldest(size)

            # Create resource
            resource = Resource(
                resource_id=resource_id,
                resource_type=resource_type,
                data=data,
                ttl=ttl or self.default_ttl,
                size=size
            )

            # Store resource
            self.resources[resource_id] = resource
            if resource_type not in self.resource_types:
                self.resource_types[resource_type] = set()
            self.resource_types[resource_type].add(resource_id)

            self.total_size += size
            self.stats["total_created"] += 1

            logger.debug(
                f"Acquired resource {resource_id} ({resource_type}), "
                f"size={size}, total={self.total_size}"
            )

            return resource

    async def release(self, resource_id: str) -> bool:
        """Release a resource.

        Args:
            resource_id: Resource ID to release

        Returns:
            True if released, False if not found
        """
        async with self.lock:
            resource = self.resources.get(resource_id)
            if not resource:
                return False

            # Remove from tracking
            del self.resources[resource_id]
            if resource.resource_type in self.resource_types:
                self.resource_types[resource.resource_type].discard(resource_id)

            self.total_size -= resource.size
            self.stats["total_released"] += 1

            logger.debug(f"Released resource {resource_id}")
            return True

    async def get(self, resource_id: str) -> Optional[Resource]:
        """Get resource by ID.

        Args:
            resource_id: Resource ID

        Returns:
            Resource or None
        """
        async with self.lock:
            resource = self.resources.get(resource_id)
            if resource:
                resource.last_accessed = datetime.now()
            return resource

    async def get_by_type(self, resource_type: str) -> list[Resource]:
        """Get all resources of a type.

        Args:
            resource_type: Resource type

        Returns:
            List of resources
        """
        async with self.lock:
            resource_ids = self.resource_types.get(resource_type, set())
            return [
                self.resources[rid]
                for rid in resource_ids
                if rid in self.resources
            ]

    async def _cleanup_expired(self) -> int:
        """Cleanup expired resources (must hold lock).

        Returns:
            Number of resources cleaned up
        """
        expired = [
            rid for rid, res in self.resources.items()
            if res.is_expired
        ]

        for rid in expired:
            resource = self.resources[rid]
            del self.resources[rid]
            if resource.resource_type in self.resource_types:
                self.resource_types[resource.resource_type].discard(rid)
            self.total_size -= resource.size
            self.stats["total_expired"] += 1

        if expired:
            logger.info(f"Cleaned up {len(expired)} expired resources")

        return len(expired)

    async def _evict_oldest(self, needed_size: int) -> None:
        """Evict oldest resources to free space (must hold lock).

        Args:
            needed_size: Size needed in bytes
        """
        # Sort by last accessed time
        sorted_resources = sorted(
            self.resources.items(),
            key=lambda x: x[1].last_accessed
        )

        freed = 0
        evicted = []

        for rid, resource in sorted_resources:
            if freed >= needed_size:
                break

            evicted.append(rid)
            freed += resource.size

        # Evict resources
        for rid in evicted:
            resource = self.resources[rid]
            del self.resources[rid]
            if resource.resource_type in self.resource_types:
                self.resource_types[resource.resource_type].discard(rid)
            self.total_size -= resource.size
            self.stats["total_evicted"] += 1

        if evicted:
            logger.warning(
                f"Evicted {len(evicted)} resources to free {freed} bytes"
            )

    async def _cleanup_loop(self) -> None:
        """Periodic cleanup loop."""
        while True:
            try:
                await asyncio.sleep(self.cleanup_interval)
                async with self.lock:
                    await self._cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cleanup loop error: {e}")

    async def cleanup_all(self) -> None:
        """Cleanup all resources."""
        async with self.lock:
            count = len(self.resources)
            self.resources.clear()
            self.resource_types.clear()
            self.total_size = 0
            logger.info(f"Cleaned up all {count} resources")

    def get_stats(self) -> dict:
        """Get resource statistics."""
        return {
            **self.stats,
            "current_resources": len(self.resources),
            "current_size_mb": self.total_size / (1024 * 1024),
            "max_size_mb": self.max_memory_bytes / (1024 * 1024),
            "utilization": self.total_size / self.max_memory_bytes,
            "resource_types": {
                rtype: len(rids)
                for rtype, rids in self.resource_types.items()
            }
        }
