"""FAI-Farm API package.

Production-ready FastAPI application with:
- Async endpoints
- WebSocket real-time updates
- Celery task queue
- Response compression
- Rate limiting
- Pagination
- OpenAPI documentation
"""

from api.main import app

__all__ = ['app']
