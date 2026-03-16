"""
Health checker for system health monitoring.

Provides:
- Component health checks
- Dependency checks
- Readiness and liveness probes
- Health status aggregation
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    """Health status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class HealthCheckResult:
    """Health check result."""
    component: str
    status: HealthStatus
    message: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    details: dict = field(default_factory=dict)
    duration_ms: float = 0


class HealthChecker:
    """System health checker.

    Features:
    - Component health checks
    - Readiness probes
    - Liveness probes
    - Dependency checks
    - Health aggregation
    """

    def __init__(self):
        """Initialize health checker."""
        self.checks: Dict[str, Callable] = {}
        self.last_results: Dict[str, HealthCheckResult] = {}
        self.check_interval = 30.0  # seconds
        self.check_task: Optional[asyncio.Task] = None

    def register_check(
        self,
        component: str,
        check_func: Callable[[], bool | HealthCheckResult]
    ) -> None:
        """Register health check for component.

        Args:
            component: Component name
            check_func: Health check function (sync or async)
        """
        self.checks[component] = check_func
        logger.info(f"Registered health check for {component}")

    async def check_component(self, component: str) -> HealthCheckResult:
        """Check health of specific component.

        Args:
            component: Component name

        Returns:
            Health check result
        """
        check_func = self.checks.get(component)
        if not check_func:
            return HealthCheckResult(
                component=component,
                status=HealthStatus.UNKNOWN,
                message="No health check registered"
            )

        start_time = datetime.now()

        try:
            # Execute check
            if asyncio.iscoroutinefunction(check_func):
                result = await check_func()
            else:
                result = check_func()

            # Calculate duration
            duration = (datetime.now() - start_time).total_seconds() * 1000

            # Convert result
            if isinstance(result, HealthCheckResult):
                result.duration_ms = duration
                return result
            elif isinstance(result, bool):
                return HealthCheckResult(
                    component=component,
                    status=HealthStatus.HEALTHY if result else HealthStatus.UNHEALTHY,
                    message="OK" if result else "Check failed",
                    duration_ms=duration
                )
            else:
                return HealthCheckResult(
                    component=component,
                    status=HealthStatus.UNKNOWN,
                    message="Invalid check result",
                    duration_ms=duration
                )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds() * 1000
            logger.error(f"Health check failed for {component}: {e}")
            return HealthCheckResult(
                component=component,
                status=HealthStatus.UNHEALTHY,
                message=f"Check error: {str(e)}",
                duration_ms=duration
            )

    async def check_all(self) -> Dict[str, HealthCheckResult]:
        """Check health of all components.

        Returns:
            Map of component to health check result
        """
        results = {}

        for component in self.checks:
            result = await self.check_component(component)
            results[component] = result
            self.last_results[component] = result

        return results

    async def get_overall_health(self) -> HealthCheckResult:
        """Get overall system health.

        Returns:
            Aggregated health result
        """
        results = await self.check_all()

        if not results:
            return HealthCheckResult(
                component="system",
                status=HealthStatus.UNKNOWN,
                message="No health checks configured"
            )

        # Aggregate status
        statuses = [r.status for r in results.values()]

        if all(s == HealthStatus.HEALTHY for s in statuses):
            overall_status = HealthStatus.HEALTHY
            message = "All components healthy"
        elif any(s == HealthStatus.UNHEALTHY for s in statuses):
            overall_status = HealthStatus.UNHEALTHY
            unhealthy = [c for c, r in results.items() if r.status == HealthStatus.UNHEALTHY]
            message = f"Unhealthy components: {', '.join(unhealthy)}"
        elif any(s == HealthStatus.DEGRADED for s in statuses):
            overall_status = HealthStatus.DEGRADED
            degraded = [c for c, r in results.items() if r.status == HealthStatus.DEGRADED]
            message = f"Degraded components: {', '.join(degraded)}"
        else:
            overall_status = HealthStatus.UNKNOWN
            message = "Unknown health status"

        return HealthCheckResult(
            component="system",
            status=overall_status,
            message=message,
            details={
                "components": {
                    c: {
                        "status": r.status.value,
                        "message": r.message,
                        "duration_ms": r.duration_ms
                    }
                    for c, r in results.items()
                }
            }
        )

    async def readiness_probe(self) -> bool:
        """Readiness probe (can accept traffic).

        Returns:
            True if ready
        """
        overall = await self.get_overall_health()
        return overall.status in (HealthStatus.HEALTHY, HealthStatus.DEGRADED)

    async def liveness_probe(self) -> bool:
        """Liveness probe (is alive).

        Returns:
            True if alive
        """
        overall = await self.get_overall_health()
        return overall.status != HealthStatus.UNHEALTHY

    async def start_periodic_checks(self, interval: float = 30.0) -> None:
        """Start periodic health checks.

        Args:
            interval: Check interval in seconds
        """
        self.check_interval = interval

        if not self.check_task:
            self.check_task = asyncio.create_task(self._check_loop())
            logger.info(f"Started periodic health checks (interval={interval}s)")

    async def stop_periodic_checks(self) -> None:
        """Stop periodic health checks."""
        if self.check_task:
            self.check_task.cancel()
            try:
                await self.check_task
            except asyncio.CancelledError:
                pass
            self.check_task = None
            logger.info("Stopped periodic health checks")

    async def _check_loop(self) -> None:
        """Periodic check loop."""
        while True:
            try:
                await asyncio.sleep(self.check_interval)
                await self.check_all()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Health check loop error: {e}")

    def get_last_results(self) -> Dict[str, HealthCheckResult]:
        """Get last health check results.

        Returns:
            Map of component to last result
        """
        return dict(self.last_results)
