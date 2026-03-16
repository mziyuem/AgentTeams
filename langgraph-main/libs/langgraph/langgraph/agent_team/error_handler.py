"""
Error handler with classification, recovery, and retry strategies.

Provides:
- Error classification (transient vs permanent)
- Error severity levels
- Automatic recovery strategies
- Error aggregation and reporting
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Type
import logging
import traceback

logger = logging.getLogger(__name__)


class ErrorCategory(Enum):
    """Error category classification."""
    TRANSIENT = "transient"  # Temporary, can retry
    PERMANENT = "permanent"  # Permanent, cannot retry
    TIMEOUT = "timeout"  # Timeout error
    VALIDATION = "validation"  # Input validation error
    RESOURCE = "resource"  # Resource exhaustion
    NETWORK = "network"  # Network error
    UNKNOWN = "unknown"  # Unknown error


class ErrorSeverity(Enum):
    """Error severity levels."""
    LOW = "low"  # Minor issue, can continue
    MEDIUM = "medium"  # Significant issue, may need attention
    HIGH = "high"  # Critical issue, requires immediate attention
    CRITICAL = "critical"  # System-level failure


@dataclass
class ErrorRecord:
    """Error record for tracking and analysis."""
    error_id: str
    error: Exception
    category: ErrorCategory
    severity: ErrorSeverity
    timestamp: datetime
    context: dict = field(default_factory=dict)
    stack_trace: str = ""
    recovered: bool = False
    recovery_action: Optional[str] = None


class ErrorHandler:
    """Comprehensive error handler with classification and recovery.

    Features:
    - Automatic error classification
    - Severity assessment
    - Recovery strategy execution
    - Error history tracking
    - Metrics collection
    """

    # Transient error types (can retry)
    TRANSIENT_ERRORS = (
        asyncio.TimeoutError,
        ConnectionError,
        TimeoutError,
    )

    # Permanent error types (cannot retry)
    PERMANENT_ERRORS = (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    )

    def __init__(
        self,
        max_error_history: int = 1000,
        enable_auto_recovery: bool = True
    ):
        """Initialize error handler.

        Args:
            max_error_history: Maximum errors to keep in history
            enable_auto_recovery: Enable automatic recovery attempts
        """
        self.max_error_history = max_error_history
        self.enable_auto_recovery = enable_auto_recovery
        self.error_history: List[ErrorRecord] = []
        self.error_counts: Dict[ErrorCategory, int] = {
            cat: 0 for cat in ErrorCategory
        }
        self.recovery_strategies: Dict[ErrorCategory, Callable] = {}

    def classify_error(self, error: Exception) -> ErrorCategory:
        """Classify error into category.

        Args:
            error: Exception to classify

        Returns:
            Error category
        """
        error_type = type(error)

        # Check transient errors
        if isinstance(error, self.TRANSIENT_ERRORS):
            return ErrorCategory.TRANSIENT

        # Check permanent errors
        if isinstance(error, self.PERMANENT_ERRORS):
            return ErrorCategory.PERMANENT

        # Check timeout
        if "timeout" in str(error).lower():
            return ErrorCategory.TIMEOUT

        # Check validation
        if "validation" in str(error).lower() or isinstance(error, ValueError):
            return ErrorCategory.VALIDATION

        # Check resource
        if "memory" in str(error).lower() or "resource" in str(error).lower():
            return ErrorCategory.RESOURCE

        # Check network
        if "network" in str(error).lower() or "connection" in str(error).lower():
            return ErrorCategory.NETWORK

        return ErrorCategory.UNKNOWN

    def assess_severity(
        self,
        error: Exception,
        category: ErrorCategory,
        context: Optional[dict] = None
    ) -> ErrorSeverity:
        """Assess error severity.

        Args:
            error: Exception
            category: Error category
            context: Error context

        Returns:
            Error severity
        """
        # Critical errors
        if category == ErrorCategory.RESOURCE:
            return ErrorSeverity.CRITICAL

        # High severity
        if category == ErrorCategory.PERMANENT:
            return ErrorSeverity.HIGH

        # Medium severity
        if category in (ErrorCategory.TIMEOUT, ErrorCategory.NETWORK):
            return ErrorSeverity.MEDIUM

        # Low severity
        if category == ErrorCategory.TRANSIENT:
            return ErrorSeverity.LOW

        # Default
        return ErrorSeverity.MEDIUM

    async def handle_error(
        self,
        error: Exception,
        context: Optional[dict] = None
    ) -> ErrorRecord:
        """Handle error with classification and recovery.

        Args:
            error: Exception to handle
            context: Error context

        Returns:
            Error record
        """
        # Classify and assess
        category = self.classify_error(error)
        severity = self.assess_severity(error, category, context)

        # Create record
        record = ErrorRecord(
            error_id=f"err_{datetime.now().timestamp()}",
            error=error,
            category=category,
            severity=severity,
            timestamp=datetime.now(),
            context=context or {},
            stack_trace=traceback.format_exc()
        )

        # Log error
        log_level = self._get_log_level(severity)
        logger.log(
            log_level,
            f"Error [{category.value}] [{severity.value}]: {error}",
            extra={"error_record": record}
        )

        # Attempt recovery
        if self.enable_auto_recovery:
            recovered = await self._attempt_recovery(record)
            record.recovered = recovered

        # Store record
        self.error_history.append(record)
        if len(self.error_history) > self.max_error_history:
            self.error_history = self.error_history[-self.max_error_history:]

        # Update counts
        self.error_counts[category] += 1

        return record

    async def _attempt_recovery(self, record: ErrorRecord) -> bool:
        """Attempt automatic recovery.

        Args:
            record: Error record

        Returns:
            True if recovered
        """
        strategy = self.recovery_strategies.get(record.category)
        if not strategy:
            return False

        try:
            await strategy(record)
            record.recovery_action = f"Applied {record.category.value} recovery"
            return True
        except Exception as e:
            logger.error(f"Recovery failed: {e}")
            return False

    def register_recovery_strategy(
        self,
        category: ErrorCategory,
        strategy: Callable[[ErrorRecord], Any]
    ) -> None:
        """Register recovery strategy for error category.

        Args:
            category: Error category
            strategy: Recovery strategy callable
        """
        self.recovery_strategies[category] = strategy

    def _get_log_level(self, severity: ErrorSeverity) -> int:
        """Get logging level for severity."""
        mapping = {
            ErrorSeverity.LOW: logging.INFO,
            ErrorSeverity.MEDIUM: logging.WARNING,
            ErrorSeverity.HIGH: logging.ERROR,
            ErrorSeverity.CRITICAL: logging.CRITICAL,
        }
        return mapping.get(severity, logging.ERROR)

    def get_error_summary(self) -> dict:
        """Get error summary statistics."""
        return {
            "total_errors": len(self.error_history),
            "by_category": dict(self.error_counts),
            "by_severity": self._count_by_severity(),
            "recovery_rate": self._calculate_recovery_rate(),
            "recent_errors": [
                {
                    "category": r.category.value,
                    "severity": r.severity.value,
                    "message": str(r.error),
                    "timestamp": r.timestamp.isoformat(),
                    "recovered": r.recovered
                }
                for r in self.error_history[-10:]
            ]
        }

    def _count_by_severity(self) -> Dict[str, int]:
        """Count errors by severity."""
        counts = {sev.value: 0 for sev in ErrorSeverity}
        for record in self.error_history:
            counts[record.severity.value] += 1
        return counts

    def _calculate_recovery_rate(self) -> float:
        """Calculate recovery success rate."""
        if not self.error_history:
            return 0.0

        recovered = sum(1 for r in self.error_history if r.recovered)
        return recovered / len(self.error_history)

    def clear_history(self) -> None:
        """Clear error history."""
        self.error_history.clear()
        self.error_counts = {cat: 0 for cat in ErrorCategory}
