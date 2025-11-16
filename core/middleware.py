"""FastAPI middleware for performance and security.

Features:
- Response compression (gzip, br)
- Request/response logging
- Request ID tracking
- Rate limiting
- CORS configuration
- Security headers
- Request timing
"""

import gzip
import time
import uuid
from typing import Callable
from datetime import datetime
import logging

from fastapi import Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.datastructures import Headers
from starlette.types import ASGIApp

from core.logging_config import get_logger, request_id_var, user_id_var
from core.metrics import MetricsCollector
from core.resilience import RateLimiter

logger = get_logger(__name__)


class CompressionMiddleware(BaseHTTPMiddleware):
    """Advanced response compression middleware.

    Supports gzip and Brotli compression with configurable thresholds.
    """

    def __init__(
        self,
        app: ASGIApp,
        minimum_size: int = 500,
        compression_level: int = 6
    ):
        """Initialize compression middleware.

        Args:
            app: ASGI application
            minimum_size: Minimum response size to compress (bytes)
            compression_level: Compression level (1-9)
        """
        super().__init__(app)
        self.minimum_size = minimum_size
        self.compression_level = compression_level

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with compression.

        Args:
            request: Incoming request
            call_next: Next middleware

        Returns:
            Response with compression if applicable
        """
        response = await call_next(request)

        # Skip compression for small responses
        if not hasattr(response, 'body'):
            return response

        body = response.body
        if len(body) < self.minimum_size:
            return response

        # Check Accept-Encoding header
        accept_encoding = request.headers.get('accept-encoding', '')

        # Try Brotli first (better compression)
        if 'br' in accept_encoding:
            try:
                import brotli
                compressed_body = brotli.compress(
                    body,
                    quality=self.compression_level
                )
                response.body = compressed_body
                response.headers['content-encoding'] = 'br'
                response.headers['content-length'] = str(len(compressed_body))
                logger.debug(f"Compressed response with Brotli: {len(body)} -> {len(compressed_body)}")
                return response
            except ImportError:
                pass

        # Fallback to gzip
        if 'gzip' in accept_encoding:
            compressed_body = gzip.compress(body, compresslevel=self.compression_level)
            response.body = compressed_body
            response.headers['content-encoding'] = 'gzip'
            response.headers['content-length'] = str(len(compressed_body))
            logger.debug(f"Compressed response with gzip: {len(body)} -> {len(compressed_body)}")

        return response


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Add unique request ID to each request for tracing."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Add request ID to request and response.

        Args:
            request: Incoming request
            call_next: Next middleware

        Returns:
            Response with X-Request-ID header
        """
        # Generate or extract request ID
        request_id = request.headers.get('x-request-id', str(uuid.uuid4()))

        # Set in context for logging
        request_id_var.set(request_id)

        # Add to request state
        request.state.request_id = request_id

        # Process request
        response = await call_next(request)

        # Add to response headers
        response.headers['X-Request-ID'] = request_id

        return response


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """Track request timing and log slow requests."""

    def __init__(
        self,
        app: ASGIApp,
        slow_request_threshold: float = 1.0
    ):
        """Initialize timing middleware.

        Args:
            app: ASGI application
            slow_request_threshold: Log warning for requests slower than this (seconds)
        """
        super().__init__(app)
        self.slow_request_threshold = slow_request_threshold
        self.metrics = MetricsCollector()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Time request processing.

        Args:
            request: Incoming request
            call_next: Next middleware

        Returns:
            Response with timing headers
        """
        start_time = time.time()

        # Process request
        response = await call_next(request)

        # Calculate duration
        duration = time.time() - start_time

        # Add timing header
        response.headers['X-Response-Time'] = f"{duration:.3f}s"

        # Log slow requests
        if duration > self.slow_request_threshold:
            logger.warning(
                f"Slow request: {request.method} {request.url.path} "
                f"took {duration:.3f}s"
            )

        # Record metrics
        self.metrics.observe_histogram(
            'http_request_duration_seconds',
            duration,
            {
                'method': request.method,
                'path': request.url.path,
                'status': response.status_code
            }
        )

        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware."""

    def __init__(
        self,
        app: ASGIApp,
        rate_limiter: RateLimiter
    ):
        """Initialize rate limit middleware.

        Args:
            app: ASGI application
            rate_limiter: Rate limiter instance
        """
        super().__init__(app)
        self.rate_limiter = rate_limiter

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Check rate limit before processing request.

        Args:
            request: Incoming request
            call_next: Next middleware

        Returns:
            Response or 429 Too Many Requests
        """
        # Get client identifier (IP or user ID)
        client_id = self._get_client_id(request)

        # Check rate limit
        if not self.rate_limiter.allow_request(client_id):
            logger.warning(f"Rate limit exceeded for {client_id}")
            return Response(
                content='{"error": "Rate limit exceeded. Please try again later."}',
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={
                    'Content-Type': 'application/json',
                    'Retry-After': '60'
                }
            )

        # Process request
        response = await call_next(request)

        # Add rate limit headers
        limits = self.rate_limiter.get_limits(client_id)
        response.headers['X-RateLimit-Limit'] = str(limits['limit'])
        response.headers['X-RateLimit-Remaining'] = str(limits['remaining'])
        response.headers['X-RateLimit-Reset'] = str(limits['reset'])

        return response

    def _get_client_id(self, request: Request) -> str:
        """Get client identifier for rate limiting.

        Args:
            request: Incoming request

        Returns:
            Client identifier (user ID or IP)
        """
        # Try to get user ID from auth
        if hasattr(request.state, 'user_id'):
            return request.state.user_id

        # Fallback to IP address
        forwarded = request.headers.get('x-forwarded-for')
        if forwarded:
            return forwarded.split(',')[0].strip()

        return request.client.host if request.client else 'unknown'


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Add security headers.

        Args:
            request: Incoming request
            call_next: Next middleware

        Returns:
            Response with security headers
        """
        response = await call_next(request)

        # Security headers
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'

        # CSP header
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self'"
        )

        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log all HTTP requests and responses."""

    def __init__(
        self,
        app: ASGIApp,
        log_request_body: bool = False,
        log_response_body: bool = False
    ):
        """Initialize logging middleware.

        Args:
            app: ASGI application
            log_request_body: Whether to log request body
            log_response_body: Whether to log response body
        """
        super().__init__(app)
        self.log_request_body = log_request_body
        self.log_response_body = log_response_body

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Log request and response.

        Args:
            request: Incoming request
            call_next: Next middleware

        Returns:
            Response
        """
        # Log request
        request_log = {
            'method': request.method,
            'url': str(request.url),
            'path': request.url.path,
            'query_params': dict(request.query_params),
            'headers': dict(request.headers),
            'client': f"{request.client.host}:{request.client.port}" if request.client else None,
        }

        if self.log_request_body and request.method in ['POST', 'PUT', 'PATCH']:
            try:
                body = await request.body()
                request_log['body'] = body.decode('utf-8')[:1000]  # Limit to 1000 chars
            except:
                pass

        logger.info(f"Request: {request.method} {request.url.path}", extra=request_log)

        # Process request
        start_time = time.time()
        response = await call_next(request)
        duration = time.time() - start_time

        # Log response
        response_log = {
            'status_code': response.status_code,
            'duration': f"{duration:.3f}s",
            'headers': dict(response.headers),
        }

        if self.log_response_body and hasattr(response, 'body'):
            try:
                response_log['body'] = response.body.decode('utf-8')[:1000]
            except:
                pass

        log_level = logging.INFO if response.status_code < 400 else logging.ERROR
        logger.log(
            log_level,
            f"Response: {response.status_code} for {request.method} {request.url.path}",
            extra=response_log
        )

        return response


def setup_middleware(app):
    """Setup all middleware for the FastAPI application.

    Args:
        app: FastAPI application instance
    """
    from config import get_config
    from core.resilience import RateLimiter

    config = get_config()

    # CORS middleware (should be first)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.security.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Security headers
    app.add_middleware(SecurityHeadersMiddleware)

    # Request ID tracking
    app.add_middleware(RequestIDMiddleware)

    # Request timing
    app.add_middleware(
        RequestTimingMiddleware,
        slow_request_threshold=1.0
    )

    # Rate limiting (if enabled)
    if config.security.enable_rate_limiting:
        rate_limiter = RateLimiter(
            max_requests=config.security.rate_limit_per_minute,
            window_seconds=60
        )
        app.add_middleware(RateLimitMiddleware, rate_limiter=rate_limiter)

    # Compression (should be near the end)
    app.add_middleware(
        CompressionMiddleware,
        minimum_size=500,
        compression_level=6
    )

    # Request/response logging (last, so it sees final response)
    if config.logging.log_requests:
        app.add_middleware(
            RequestLoggingMiddleware,
            log_request_body=config.logging.log_request_body,
            log_response_body=config.logging.log_response_body
        )

    logger.info("All middleware configured")
