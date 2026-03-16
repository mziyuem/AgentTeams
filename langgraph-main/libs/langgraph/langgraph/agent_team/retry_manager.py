"""
Retry manager with intelligent retry strategies.

Provides:
- Exponential backoff
- Jitter for distributed systems
- Configurable retry policies
- Retry budget management
- Conditional retry logic
"""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Optional, Type
import logging

logger = logging.getLogger(__name__)


class RetryStrategy(Enum):
    """Retry strategy types."""
    EXPONENTIAL = "exponential"
    LINEAR = "linear"
    FIXED = "fixed"
    FIBONACCI = "fibonacci"


@dataclass
class RetryPolicy:
    """Retry policy configuration."""
    max_attempts: int = 3
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL
    base_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True
    jitter_factor: float = 0.1
    retry_on: tuple[Type[Exception], ...] = (Exception,)
    retry_budget: Optional[int] = None  # Max retries across all operations


class RetryManager:
    """Intelligent retry manager with multiple strategies.

    Features:
    - Multiple retry strategies
    - Exponential backoff with jitter
    - Retry budget management
    - Conditional retry logic
    - Retry statistics
    """

    def __init__(
        self,
        default_policy: Optional[RetryPolicy] = None,
        enable_metrics: bool = True
    ):
        """Initialize retry manager.

        Args:
            default_policy: Default retry policy
            enable_metrics: Enable retry metrics collection
        """
        self.default_policy = default_policy or RetryPolicy()
        self.enable_metrics = enable_metrics
        self.retry_count = 0
        self.success_count = 0
        self.failure_count = 0
        self.total_retry_delay = 0.0
        self.retry_budget_used = 0

    async def execute_with_retry(
        self,
        func: Callable,
        *args,
        policy: Optional[RetryPolicy] = None,
        **kwargs
    ) -> Any:
        """Execute function with retry logic.

        Args:
            func: Function to execute (sync or async)
            *args: Function arguments
            policy: Retry policy (uses default if not provided)
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            Exception: If all retry attempts fail
        """
        policy = policy or self.default_policy
        last_exception = None

        # Check retry budget
        if policy.retry_budget is not None:
            if self.retry_budget_used >= policy.retry_budget:
                raise RuntimeError("Retry budget exhausted")

        for attempt in range(policy.max_attempts):
            try:
                # Execute function
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)

                # Success
                if self.enable_metrics:
                    self.success_count += 1
                    if attempt > 0:
                        self.retry_count += attempt

                return result

            except Exception as e:
                last_exception = e

                # Check if should retry
                if not self._should_retry(e, policy):
                    if self.enable_metrics:
                        self.failure_count += 1
                    raise

                # Last attempt
                if attempt == policy.max_attempts - 1:
                    if self.enable_metrics:
                        self.failure_count += 1
                    raise

                # Calculate delay
                delay = self._calculate_delay(attempt, policy)

                # Log retry
                logger.warning(
                    f"Attempt {attempt + 1}/{policy.max_attempts} failed: {e}. "
                    f"Retrying in {delay:.2f}s..."
                )

                # Update metrics
                if self.enable_metrics:
                    self.total_retry_delay += delay

                # Update budget
                if policy.retry_budget is not None:
                    self.retry_budget_used += 1

                # Wait before retry
                await asyncio.sleep(delay)

        # Should not reach here, but just in case
        if last_exception:
            raise last_exception

    def _should_retry(self, error: Exception, policy: RetryPolicy) -> bool:
        """Check if error should trigger retry.

        Args:
            error: Exception that occurred
            policy: Retry policy

        Returns:
            True if should retry
        """
        return isinstance(error, policy.retry_on)

    def _calculate_delay(self, attempt: int, policy: RetryPolicy) -> float:
        """Calculate retry delay based on strategy.

        Args:
            attempt: Current attempt number (0-indexed)
            policy: Retry policy

        Returns:
            Delay in seconds
        """
        if policy.strategy == RetryStrategy.FIXED:
            delay = policy.base_delay

        elif policy.strategy == RetryStrategy.LINEAR:
            delay = policy.base_delay * (attempt + 1)

        elif policy.strategy == RetryStrategy.EXPONENTIAL:
            delay = policy.base_delay * (policy.exponential_base ** attempt)

        elif policy.strategy == RetryStrategy.FIBONACCI:
            delay = policy.base_delay * self._fibonacci(attempt + 1)

        else:
            delay = policy.base_delay

        # Apply max delay
        delay = min(delay, policy.max_delay)

        # Apply jitter
        if policy.jitter:
            jitter_amount = delay * policy.jitter_factor
            delay += random.uniform(-jitter_amount, jitter_amount)

        return max(0, delay)

    def _fibonacci(self, n: int) -> int:
        """Calculate nth Fibonacci number."""
        if n <= 1:
            return n
        a, b = 0, 1
        for _ in range(n - 1):
            a, b = b, a + b
        return b

    def reset_budget(self) -> None:
        """Reset retry budget."""
        self.retry_budget_used = 0

    def get_stats(self) -> dict:
        """Get retry statistics."""
        total_attempts = self.success_count + self.failure_count
        return {
            "total_attempts": total_attempts,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "retry_count": self.retry_count,
            "success_rate": (
                self.success_count / total_attempts
                if total_attempts > 0 else 0
            ),
            "avg_retry_delay": (
                self.total_retry_delay / self.retry_count
                if self.retry_count > 0 else 0
            ),
            "retry_budget_used": self.retry_budget_used,
        }

    def clear_stats(self) -> None:
        """Clear retry statistics."""
        self.retry_count = 0
        self.success_count = 0
        self.failure_count = 0
        self.total_retry_delay = 0.0
