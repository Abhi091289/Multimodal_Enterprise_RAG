from api.routes.auth import router as auth_router
from api.routes.ingest import router as ingest_router
from api.routes.query import router as query_router
from api.routes.admin import router as admin_router

__all__ = ["auth_router", "ingest_router", "query_router", "admin_router"]
