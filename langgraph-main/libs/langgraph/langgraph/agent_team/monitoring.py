"""
Monitoring system with Prometheus metrics integration.

Provides:
- Prometheus metrics collection
- Custom metrics registration
- Performance tracking
- System health metrics
- Export endpoints
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class Metric:
    """Metric data point."""
    name: str
    value: float
    timestamp: datetime = field(default_factory=datetime.now)
    labels: dict = field(default_factory=dict)
    metric_type: str = "gauge"  # gauge, counter, histogram


class MonitoringSystem:
    """Monitoring system with metrics collection.

    Features:
    - Prometheus-compatible metrics
    - Custom metric registration
    - Automatic metric aggregation
    - Time-series data collection
    - Export capabilities
    """

    def __init__(
        self,
        namespace: str = "agent_team",
        enable_prometheus: bool = True
    ):
        """Initialize monitoring system.

        Args:
            namespace: Metric namespace
            enable_prometheus: Enable Prometheus integration
        """
        self.namespace = namespace
        self.enable_prometheus = enable_prometheus
        self.metrics: Dict[str, list[Metric]] = {}
        self.counters: Dict[str, float] = {}
        self.gauges: Dict[str, float] = {}
        self.histograms: Dict[str, list[float]] = {}

        # Initialize core metrics
        self._init_core_metrics()

    def _init_core_metrics(self) -> None:
        """Initialize core metrics."""
        self.counters.update({
            "tasks_total": 0,
            "tasks_completed": 0,
            "tasks_failed": 0,
            "iterations_total": 0,
            "errors_total": 0,
        })

        self.gauges.update({
            "active_tasks": 0,
            "memory_usage_mb": 0,
            "task_tree_depth": 0,
        })

    def increment_counter(
        self,
        name: str,
        value: float = 1.0,
        labels: Optional[dict] = None
    ) -> None:
        """Increment counter metric.

        Args:
            name: Metric name
            value: Increment value
            labels: Metric labels
        """
        full_name = f"{self.namespace}_{name}"
        self.counters[full_name] = self.counters.get(full_name, 0) + value

        # Record metric
        self._record_metric(Metric(
            name=full_name,
            value=self.counters[full_name],
            labels=labels or {},
            metric_type="counter"
        ))

    def set_gauge(
        self,
        name: str,
        value: float,
        labels: Optional[dict] = None
    ) -> None:
        """Set gauge metric.

        Args:
            name: Metric name
            value: Gauge value
            labels: Metric labels
        """
        full_name = f"{self.namespace}_{name}"
        self.gauges[full_name] = value

        # Record metric
        self._record_metric(Metric(
            name=full_name,
            value=value,
            labels=labels or {},
            metric_type="gauge"
        ))

    def observe_histogram(
        self,
        name: str,
        value: float,
        labels: Optional[dict] = None
    ) -> None:
        """Observe histogram metric.

        Args:
            name: Metric name
            value: Observed value
            labels: Metric labels
        """
        full_name = f"{self.namespace}_{name}"
        if full_name not in self.histograms:
            self.histograms[full_name] = []

        self.histograms[full_name].append(value)

        # Record metric
        self._record_metric(Metric(
            name=full_name,
            value=value,
            labels=labels or {},
            metric_type="histogram"
        ))

    def _record_metric(self, metric: Metric) -> None:
        """Record metric in history."""
        if metric.name not in self.metrics:
            self.metrics[metric.name] = []

        self.metrics[metric.name].append(metric)

        # Keep last 1000 data points per metric
        if len(self.metrics[metric.name]) > 1000:
            self.metrics[metric.name] = self.metrics[metric.name][-1000:]

    def record_task_start(self, task_id: str, agent_name: str) -> None:
        """Record task start."""
        self.increment_counter("tasks_total", labels={"agent": agent_name})
        self.set_gauge("active_tasks", self.gauges.get(f"{self.namespace}_active_tasks", 0) + 1)

    def record_task_complete(
        self,
        task_id: str,
        agent_name: str,
        duration: float,
        iterations: int
    ) -> None:
        """Record task completion."""
        self.increment_counter("tasks_completed", labels={"agent": agent_name})
        self.increment_counter("iterations_total", value=iterations)
        self.observe_histogram("task_duration_seconds", duration, labels={"agent": agent_name})
        self.observe_histogram("task_iterations", iterations, labels={"agent": agent_name})
        self.set_gauge("active_tasks", max(0, self.gauges.get(f"{self.namespace}_active_tasks", 0) - 1))

    def record_task_failed(self, task_id: str, agent_name: str, reason: str) -> None:
        """Record task failure."""
        self.increment_counter("tasks_failed", labels={"agent": agent_name, "reason": reason})
        self.set_gauge("active_tasks", max(0, self.gauges.get(f"{self.namespace}_active_tasks", 0) - 1))

    def record_error(self, error_type: str, severity: str) -> None:
        """Record error."""
        self.increment_counter("errors_total", labels={"type": error_type, "severity": severity})

    def update_memory_usage(self, memory_mb: float) -> None:
        """Update memory usage metric."""
        self.set_gauge("memory_usage_mb", memory_mb)

    def update_task_tree_depth(self, depth: int) -> None:
        """Update task tree depth metric."""
        self.set_gauge("task_tree_depth", depth)

    def get_metrics_summary(self) -> dict:
        """Get metrics summary."""
        return {
            "counters": dict(self.counters),
            "gauges": dict(self.gauges),
            "histograms": {
                name: {
                    "count": len(values),
                    "sum": sum(values),
                    "avg": sum(values) / len(values) if values else 0,
                    "min": min(values) if values else 0,
                    "max": max(values) if values else 0,
                }
                for name, values in self.histograms.items()
            }
        }

    def export_prometheus(self) -> str:
        """Export metrics in Prometheus format.

        Returns:
            Prometheus-formatted metrics
        """
        lines = []

        # Export counters
        for name, value in self.counters.items():
            lines.append(f"# TYPE {name} counter")
            lines.append(f"{name} {value}")

        # Export gauges
        for name, value in self.gauges.items():
            lines.append(f"# TYPE {name} gauge")
            lines.append(f"{name} {value}")

        # Export histograms
        for name, values in self.histograms.items():
            if not values:
                continue

            lines.append(f"# TYPE {name} histogram")
            lines.append(f"{name}_count {len(values)}")
            lines.append(f"{name}_sum {sum(values)}")

            # Calculate buckets
            buckets = [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10]
            for bucket in buckets:
                count = sum(1 for v in values if v <= bucket)
                lines.append(f'{name}_bucket{{le="{bucket}"}} {count}')
            lines.append(f'{name}_bucket{{le="+Inf"}} {len(values)}')

        return "\n".join(lines)

    def reset_metrics(self) -> None:
        """Reset all metrics."""
        self.metrics.clear()
        self.counters.clear()
        self.gauges.clear()
        self.histograms.clear()
        self._init_core_metrics()
        logger.info("Metrics reset")
