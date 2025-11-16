"""Production-grade monitoring and metrics.

Features:
- Prometheus metrics integration
- Custom metric types (Counter, Gauge, Histogram, Summary)
- Business metrics tracking
- Performance metrics
- System metrics
- Alerting integration
"""

from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import time
import psutil
import logging


logger = logging.getLogger(__name__)


# Check if prometheus_client is available
try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        Summary,
        CollectorRegistry,
        generate_latest,
        CONTENT_TYPE_LATEST,
        push_to_gateway,
    )
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    logger.warning("prometheus_client not installed - metrics will use fallback")


class MetricType(Enum):
    """Metric types."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


@dataclass
class MetricValue:
    """Metric value with timestamp."""
    value: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    labels: Dict[str, str] = field(default_factory=dict)


class FallbackMetric:
    """Fallback metric when Prometheus is not available."""

    def __init__(self, name: str, description: str = ""):
        """Initialize fallback metric."""
        self.name = name
        self.description = description
        self.values: List[MetricValue] = []

    def inc(self, value: float = 1.0):
        """Increment counter."""
        self.values.append(MetricValue(value=value))

    def dec(self, value: float = 1.0):
        """Decrement gauge."""
        self.values.append(MetricValue(value=-value))

    def set(self, value: float):
        """Set gauge value."""
        self.values.append(MetricValue(value=value))

    def observe(self, value: float):
        """Observe histogram/summary value."""
        self.values.append(MetricValue(value=value))

    def labels(self, **kwargs):
        """Set labels (returns self for chaining)."""
        return self

    def get_latest(self) -> Optional[float]:
        """Get latest value."""
        return self.values[-1].value if self.values else None


class MetricsCollector:
    """Central metrics collector."""

    def __init__(
        self,
        enable_prometheus: bool = True,
        namespace: str = "fai_farm",
    ):
        """
        Initialize metrics collector.

        Args:
            enable_prometheus: Use Prometheus client if available
            namespace: Metric namespace
        """
        self.namespace = namespace
        self.enable_prometheus = enable_prometheus and PROMETHEUS_AVAILABLE

        if self.enable_prometheus:
            self.registry = CollectorRegistry()
        else:
            self.registry = None

        self.metrics: Dict[str, Any] = {}

        # Initialize standard metrics
        self._init_standard_metrics()

    def _init_standard_metrics(self):
        """Initialize standard application metrics."""
        # Simulation metrics
        self.register_counter(
            "simulations_total",
            "Total number of simulations run",
            ["scenario", "status"]
        )

        self.register_gauge(
            "active_simulations",
            "Number of currently active simulations"
        )

        self.register_histogram(
            "simulation_duration_seconds",
            "Simulation duration in seconds",
            ["scenario"]
        )

        self.register_counter(
            "tasks_completed_total",
            "Total number of tasks completed",
            ["agent_type", "task_type"]
        )

        self.register_gauge(
            "cells_harvested",
            "Number of cells harvested",
            ["simulation_id"]
        )

        self.register_histogram(
            "task_duration_seconds",
            "Task execution duration",
            ["task_type"]
        )

        # API metrics
        self.register_counter(
            "http_requests_total",
            "Total HTTP requests",
            ["method", "endpoint", "status"]
        )

        self.register_histogram(
            "http_request_duration_seconds",
            "HTTP request duration",
            ["method", "endpoint"]
        )

        # System metrics
        self.register_gauge(
            "cpu_usage_percent",
            "CPU usage percentage"
        )

        self.register_gauge(
            "memory_usage_bytes",
            "Memory usage in bytes"
        )

        self.register_gauge(
            "active_threads",
            "Number of active threads"
        )

        # Error metrics
        self.register_counter(
            "errors_total",
            "Total number of errors",
            ["error_type", "component"]
        )

    def register_counter(
        self,
        name: str,
        description: str = "",
        labels: Optional[List[str]] = None
    ):
        """Register a counter metric."""
        full_name = f"{self.namespace}_{name}"

        if self.enable_prometheus:
            metric = Counter(
                full_name,
                description,
                labelnames=labels or [],
                registry=self.registry
            )
        else:
            metric = FallbackMetric(full_name, description)

        self.metrics[name] = metric
        return metric

    def register_gauge(
        self,
        name: str,
        description: str = "",
        labels: Optional[List[str]] = None
    ):
        """Register a gauge metric."""
        full_name = f"{self.namespace}_{name}"

        if self.enable_prometheus:
            metric = Gauge(
                full_name,
                description,
                labelnames=labels or [],
                registry=self.registry
            )
        else:
            metric = FallbackMetric(full_name, description)

        self.metrics[name] = metric
        return metric

    def register_histogram(
        self,
        name: str,
        description: str = "",
        labels: Optional[List[str]] = None,
        buckets: Optional[List[float]] = None
    ):
        """Register a histogram metric."""
        full_name = f"{self.namespace}_{name}"

        if self.enable_prometheus:
            kwargs = {
                "name": full_name,
                "documentation": description,
                "labelnames": labels or [],
                "registry": self.registry
            }
            if buckets:
                kwargs["buckets"] = buckets

            metric = Histogram(**kwargs)
        else:
            metric = FallbackMetric(full_name, description)

        self.metrics[name] = metric
        return metric

    def register_summary(
        self,
        name: str,
        description: str = "",
        labels: Optional[List[str]] = None
    ):
        """Register a summary metric."""
        full_name = f"{self.namespace}_{name}"

        if self.enable_prometheus:
            metric = Summary(
                full_name,
                description,
                labelnames=labels or [],
                registry=self.registry
            )
        else:
            metric = FallbackMetric(full_name, description)

        self.metrics[name] = metric
        return metric

    def get_metric(self, name: str):
        """Get metric by name."""
        return self.metrics.get(name)

    def collect_system_metrics(self):
        """Collect system-level metrics."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            self.metrics["cpu_usage_percent"].set(cpu_percent)

            # Memory usage
            memory = psutil.virtual_memory()
            self.metrics["memory_usage_bytes"].set(memory.used)

            # Thread count
            import threading
            self.metrics["active_threads"].set(threading.active_count())

        except Exception as e:
            logger.error(f"Error collecting system metrics: {e}")

    def export_metrics(self) -> bytes:
        """Export metrics in Prometheus format."""
        if self.enable_prometheus:
            return generate_latest(self.registry)
        else:
            # Fallback: return JSON
            import json
            metrics_data = {
                name: {
                    "latest": metric.get_latest(),
                    "count": len(metric.values)
                }
                for name, metric in self.metrics.items()
            }
            return json.dumps(metrics_data).encode('utf-8')

    def push_to_gateway(self, gateway_url: str, job: str):
        """Push metrics to Prometheus Pushgateway."""
        if self.enable_prometheus:
            try:
                push_to_gateway(
                    gateway_url,
                    job=job,
                    registry=self.registry
                )
                logger.info(f"Pushed metrics to gateway: {gateway_url}")
            except Exception as e:
                logger.error(f"Failed to push metrics: {e}")


# Global metrics collector
metrics_collector = MetricsCollector()


class PerformanceTracker:
    """Track performance metrics for operations."""

    def __init__(self, operation: str, metrics_collector: Optional[MetricsCollector] = None):
        """
        Initialize performance tracker.

        Args:
            operation: Operation name
            metrics_collector: Metrics collector instance
        """
        self.operation = operation
        self.metrics_collector = metrics_collector or globals()["metrics_collector"]
        self.start_time = None
        self.end_time = None

    def __enter__(self):
        """Start tracking."""
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """End tracking and record metrics."""
        self.end_time = time.time()
        duration = self.end_time - self.start_time

        # Record duration
        metric_name = f"{self.operation}_duration_seconds"
        if metric := self.metrics_collector.get_metric(metric_name):
            metric.observe(duration)

        logger.debug(f"Operation {self.operation} took {duration:.3f}s")


def track_performance(operation: str):
    """Decorator to track function performance."""
    def decorator(func: Callable) -> Callable:
        import functools

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with PerformanceTracker(operation):
                return func(*args, **kwargs)

        return wrapper
    return decorator


class BusinessMetrics:
    """Track business-level metrics."""

    def __init__(self, metrics_collector: Optional[MetricsCollector] = None):
        """Initialize business metrics."""
        self.metrics = metrics_collector or globals()["metrics_collector"]

    def track_simulation_started(self, scenario: str):
        """Track simulation start."""
        self.metrics.get_metric("simulations_total").labels(
            scenario=scenario,
            status="started"
        ).inc()

        self.metrics.get_metric("active_simulations").inc()

    def track_simulation_completed(self, scenario: str, duration: float):
        """Track simulation completion."""
        self.metrics.get_metric("simulations_total").labels(
            scenario=scenario,
            status="completed"
        ).inc()

        self.metrics.get_metric("active_simulations").dec()

        self.metrics.get_metric("simulation_duration_seconds").labels(
            scenario=scenario
        ).observe(duration)

    def track_task_completed(self, agent_type: str, task_type: str, duration: float):
        """Track task completion."""
        self.metrics.get_metric("tasks_completed_total").labels(
            agent_type=agent_type,
            task_type=task_type
        ).inc()

        self.metrics.get_metric("task_duration_seconds").labels(
            task_type=task_type
        ).observe(duration)

    def track_harvest(self, simulation_id: str, cells_harvested: int):
        """Track harvest metrics."""
        self.metrics.get_metric("cells_harvested").labels(
            simulation_id=simulation_id
        ).set(cells_harvested)

    def track_http_request(
        self,
        method: str,
        endpoint: str,
        status: int,
        duration: float
    ):
        """Track HTTP request metrics."""
        self.metrics.get_metric("http_requests_total").labels(
            method=method,
            endpoint=endpoint,
            status=str(status)
        ).inc()

        self.metrics.get_metric("http_request_duration_seconds").labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)

    def track_error(self, error_type: str, component: str):
        """Track error occurrence."""
        self.metrics.get_metric("errors_total").labels(
            error_type=error_type,
            component=component
        ).inc()


# Global business metrics instance
business_metrics = BusinessMetrics()
