"""Production-grade error handling and resilience utilities.

Features:
- Retry mechanisms with exponential backoff
- Circuit breaker pattern
- Rate limiting
- Timeout handling
- Graceful degradation
- Error tracking and alerting
"""

import time
import functools
import asyncio
from typing import Callable, Optional, Type, Tuple, Any
from enum import Enum
import logging
from datetime import datetime, timedelta
from collections import deque
import threading


logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class RetryStrategy(Enum):
    """Retry strategy types."""
    FIXED = "fixed"
    EXPONENTIAL = "exponential"
    LINEAR = "linear"


class CircuitBreaker:
    """Circuit breaker implementation for fault tolerance."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: Type[Exception] = Exception,
    ):
        """
        Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds before attempting recovery
            expected_exception: Exception type to catch
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception

        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitState.CLOSED
        self._lock = threading.Lock()

    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Execute function with circuit breaker protection.

        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            Exception: If circuit is open or function fails
        """
        with self._lock:
            if self.state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    self.state = CircuitState.HALF_OPEN
                    logger.info("Circuit breaker: Attempting recovery (HALF_OPEN)")
                else:
                    raise Exception("Circuit breaker is OPEN - service unavailable")

        try:
            result = func(*args, **kwargs)

            with self._lock:
                if self.state == CircuitState.HALF_OPEN:
                    self._reset()
                    logger.info("Circuit breaker: Recovery successful (CLOSED)")

            return result

        except self.expected_exception as e:
            with self._lock:
                self.failure_count += 1
                self.last_failure_time = datetime.now()

                if self.failure_count >= self.failure_threshold:
                    self.state = CircuitState.OPEN
                    logger.error(
                        f"Circuit breaker: OPENED after {self.failure_count} failures"
                    )

            raise

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self.last_failure_time is None:
            return True

        return (datetime.now() - self.last_failure_time).total_seconds() >= self.recovery_timeout

    def _reset(self):
        """Reset circuit breaker to closed state."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = None


def retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL,
):
    """
    Decorator for retry logic with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts
        delay: Initial delay in seconds
        backoff: Backoff multiplier for exponential strategy
        exceptions: Tuple of exceptions to catch
        strategy: Retry strategy to use

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            attempt = 0
            current_delay = delay

            while attempt < max_attempts:
                try:
                    return func(*args, **kwargs)

                except exceptions as e:
                    attempt += 1

                    if attempt >= max_attempts:
                        logger.error(
                            f"Function {func.__name__} failed after {max_attempts} attempts: {e}"
                        )
                        raise

                    logger.warning(
                        f"Function {func.__name__} failed (attempt {attempt}/{max_attempts}), "
                        f"retrying in {current_delay}s: {e}"
                    )

                    time.sleep(current_delay)

                    # Calculate next delay
                    if strategy == RetryStrategy.EXPONENTIAL:
                        current_delay *= backoff
                    elif strategy == RetryStrategy.LINEAR:
                        current_delay += delay

            return None

        return wrapper
    return decorator


def async_retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
):
    """
    Async version of retry decorator.

    Args:
        max_attempts: Maximum number of retry attempts
        delay: Initial delay in seconds
        backoff: Backoff multiplier
        exceptions: Tuple of exceptions to catch

    Returns:
        Decorated async function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            attempt = 0
            current_delay = delay

            while attempt < max_attempts:
                try:
                    return await func(*args, **kwargs)

                except exceptions as e:
                    attempt += 1

                    if attempt >= max_attempts:
                        logger.error(
                            f"Async function {func.__name__} failed after {max_attempts} attempts: {e}"
                        )
                        raise

                    logger.warning(
                        f"Async function {func.__name__} failed (attempt {attempt}/{max_attempts}), "
                        f"retrying in {current_delay}s: {e}"
                    )

                    await asyncio.sleep(current_delay)
                    current_delay *= backoff

            return None

        return wrapper
    return decorator


class RateLimiter:
    """Token bucket rate limiter."""

    def __init__(self, rate: int, per: float = 1.0):
        """
        Initialize rate limiter.

        Args:
            rate: Number of requests allowed
            per: Time period in seconds
        """
        self.rate = rate
        self.per = per
        self.allowance = rate
        self.last_check = time.time()
        self._lock = threading.Lock()

    def is_allowed(self) -> bool:
        """
        Check if request is allowed.

        Returns:
            True if request is within rate limit
        """
        with self._lock:
            current = time.time()
            time_passed = current - self.last_check
            self.last_check = current

            # Replenish tokens
            self.allowance += time_passed * (self.rate / self.per)

            if self.allowance > self.rate:
                self.allowance = self.rate

            # Check if request allowed
            if self.allowance < 1.0:
                return False

            self.allowance -= 1.0
            return True

    def wait_if_needed(self):
        """Block until request is allowed."""
        while not self.is_allowed():
            time.sleep(0.1)


def rate_limit(rate: int, per: float = 1.0):
    """
    Decorator for rate limiting.

    Args:
        rate: Number of requests allowed
        per: Time period in seconds

    Returns:
        Decorated function
    """
    limiter = RateLimiter(rate, per)

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            limiter.wait_if_needed()
            return func(*args, **kwargs)

        return wrapper
    return decorator


class TimeoutError(Exception):
    """Timeout exception."""
    pass


def timeout(seconds: float):
    """
    Decorator for function timeout.

    Args:
        seconds: Timeout in seconds

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            import signal

            def timeout_handler(signum, frame):
                raise TimeoutError(f"Function {func.__name__} timed out after {seconds}s")

            # Set the signal handler and alarm
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(int(seconds))

            try:
                result = func(*args, **kwargs)
            finally:
                signal.alarm(0)

            return result

        return wrapper
    return decorator


class HealthCheck:
    """Health check manager."""

    def __init__(self):
        """Initialize health check manager."""
        self.checks = {}
        self.last_results = {}

    def register(self, name: str, check_func: Callable[[], bool]):
        """
        Register a health check.

        Args:
            name: Check name
            check_func: Function that returns True if healthy
        """
        self.checks[name] = check_func
        logger.info(f"Registered health check: {name}")

    def run_checks(self) -> dict:
        """
        Run all health checks.

        Returns:
            Dictionary with check results
        """
        results = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "checks": {}
        }

        for name, check_func in self.checks.items():
            try:
                is_healthy = check_func()
                results["checks"][name] = {
                    "status": "healthy" if is_healthy else "unhealthy",
                    "healthy": is_healthy
                }

                if not is_healthy:
                    results["status"] = "degraded"

            except Exception as e:
                logger.error(f"Health check {name} failed: {e}")
                results["checks"][name] = {
                    "status": "error",
                    "healthy": False,
                    "error": str(e)
                }
                results["status"] = "unhealthy"

        self.last_results = results
        return results

    def is_healthy(self) -> bool:
        """Check if system is healthy."""
        results = self.run_checks()
        return results["status"] == "healthy"


# Global health check instance
health_check = HealthCheck()


class ErrorTracker:
    """Track and analyze errors."""

    def __init__(self, window_size: int = 100):
        """
        Initialize error tracker.

        Args:
            window_size: Number of recent errors to keep
        """
        self.errors = deque(maxlen=window_size)
        self.error_counts = {}
        self._lock = threading.Lock()

    def record_error(self, error: Exception, context: Optional[dict] = None):
        """
        Record an error.

        Args:
            error: Exception that occurred
            context: Additional context
        """
        with self._lock:
            error_info = {
                "type": type(error).__name__,
                "message": str(error),
                "timestamp": datetime.utcnow(),
                "context": context or {}
            }

            self.errors.append(error_info)

            error_type = type(error).__name__
            self.error_counts[error_type] = self.error_counts.get(error_type, 0) + 1

            logger.error(f"Recorded error: {error_type} - {str(error)}")

    def get_error_summary(self) -> dict:
        """Get summary of recent errors."""
        with self._lock:
            return {
                "total_errors": len(self.errors),
                "error_counts": self.error_counts.copy(),
                "recent_errors": list(self.errors)[-10:]  # Last 10 errors
            }


# Global error tracker
error_tracker = ErrorTracker()
