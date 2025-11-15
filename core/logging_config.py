"""Production-grade logging configuration.

Features:
- Structured logging (JSON format)
- Log rotation
- Multiple handlers (file, console, syslog)
- Performance tracking
- Request tracing
- Error tracking with context
- Integration with monitoring systems
"""

import logging
import logging.handlers
import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
from contextvars import ContextVar
import traceback
import uuid


# Context variables for request tracing
request_id_var: ContextVar[str] = ContextVar('request_id', default='')
user_id_var: ContextVar[str] = ContextVar('user_id', default='')


class StructuredFormatter(logging.Formatter):
    """JSON structured log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add request tracking
        if request_id := request_id_var.get():
            log_data["request_id"] = request_id
        if user_id := user_id_var.get():
            log_data["user_id"] = user_id

        # Add exception info
        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info)
            }

        # Add extra fields
        if hasattr(record, 'extra_data'):
            log_data.update(record.extra_data)

        return json.dumps(log_data)


class PerformanceFilter(logging.Filter):
    """Filter to add performance metrics to logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Add performance data to record."""
        if not hasattr(record, 'extra_data'):
            record.extra_data = {}

        # Add timing information if available
        if hasattr(record, 'duration'):
            record.extra_data['duration_ms'] = record.duration

        return True


def setup_logging(
    app_name: str = "FAI-Farm",
    log_level: str = "INFO",
    log_dir: str = "logs",
    enable_json: bool = True,
    enable_console: bool = True,
    enable_file: bool = True,
    max_bytes: int = 10485760,  # 10MB
    backup_count: int = 5
) -> None:
    """
    Setup production-grade logging.

    Args:
        app_name: Application name
        log_level: Logging level
        log_dir: Directory for log files
        enable_json: Use JSON structured logging
        enable_console: Enable console logging
        enable_file: Enable file logging
        max_bytes: Max file size before rotation
        backup_count: Number of backup files to keep
    """
    # Create logs directory
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Create formatters
    if enable_json:
        formatter = StructuredFormatter()
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

    # Console handler
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        console_handler.addFilter(PerformanceFilter())
        root_logger.addHandler(console_handler)

    # File handler with rotation
    if enable_file:
        # Main log file
        file_handler = logging.handlers.RotatingFileHandler(
            filename=Path(log_dir) / f"{app_name}.log",
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(PerformanceFilter())
        root_logger.addHandler(file_handler)

        # Error log file (errors only)
        error_handler = logging.handlers.RotatingFileHandler(
            filename=Path(log_dir) / f"{app_name}-error.log",
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        root_logger.addHandler(error_handler)

        # Performance log file
        perf_handler = logging.handlers.RotatingFileHandler(
            filename=Path(log_dir) / f"{app_name}-performance.log",
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        perf_handler.setLevel(logging.INFO)
        perf_handler.setFormatter(formatter)
        perf_handler.addFilter(PerformanceFilter())
        root_logger.addHandler(perf_handler)

    # Set specific logger levels
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)

    root_logger.info(f"Logging initialized for {app_name} at {log_level} level")


class PerformanceLogger:
    """Context manager for performance logging."""

    def __init__(self, operation: str, logger: Optional[logging.Logger] = None):
        """
        Initialize performance logger.

        Args:
            operation: Name of the operation
            logger: Logger instance
        """
        self.operation = operation
        self.logger = logger or logging.getLogger(__name__)
        self.start_time = None

    def __enter__(self):
        """Start timing."""
        self.start_time = datetime.now()
        self.logger.info(f"Starting: {self.operation}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """End timing and log."""
        duration = (datetime.now() - self.start_time).total_seconds() * 1000

        if exc_type:
            self.logger.error(
                f"Failed: {self.operation}",
                extra={'extra_data': {'duration_ms': duration, 'operation': self.operation}},
                exc_info=True
            )
        else:
            self.logger.info(
                f"Completed: {self.operation}",
                extra={'extra_data': {'duration_ms': duration, 'operation': self.operation}}
            )


def set_request_context(request_id: Optional[str] = None, user_id: Optional[str] = None):
    """
    Set request context for logging.

    Args:
        request_id: Unique request identifier
        user_id: User identifier
    """
    if request_id:
        request_id_var.set(request_id)
    else:
        request_id_var.set(str(uuid.uuid4()))

    if user_id:
        user_id_var.set(user_id)


def clear_request_context():
    """Clear request context."""
    request_id_var.set('')
    user_id_var.set('')


class AuditLogger:
    """Specialized logger for audit trails."""

    def __init__(self, audit_file: str = "logs/audit.log"):
        """
        Initialize audit logger.

        Args:
            audit_file: Path to audit log file
        """
        self.logger = logging.getLogger("AuditLogger")

        # Create audit file handler
        Path(audit_file).parent.mkdir(parents=True, exist_ok=True)

        handler = logging.handlers.RotatingFileHandler(
            filename=audit_file,
            maxBytes=10485760,
            backupCount=10
        )
        handler.setFormatter(StructuredFormatter())

        self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

    def log_action(
        self,
        action: str,
        user: str,
        resource: str,
        result: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Log an audit event.

        Args:
            action: Action performed (CREATE, READ, UPDATE, DELETE, EXECUTE)
            user: User who performed the action
            resource: Resource affected
            result: Result of the action (SUCCESS, FAILURE)
            details: Additional details
        """
        audit_data = {
            "action": action,
            "user": user,
            "resource": resource,
            "result": result,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "request_id": request_id_var.get() or str(uuid.uuid4())
        }

        if details:
            audit_data["details"] = details

        self.logger.info(
            f"AUDIT: {action} {resource} by {user} - {result}",
            extra={'extra_data': audit_data}
        )


# Global audit logger instance
audit_logger = AuditLogger()
