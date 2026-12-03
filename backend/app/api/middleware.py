import logging
import re
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import request_id_context

logger = logging.getLogger(__name__)


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        request_id = request.headers.get("X-Request-ID", "")
        if re.fullmatch(r"[A-Za-z0-9-]{1,64}", request_id) is None:
            request_id = str(uuid4())

        token = request_id_context.set(request_id)
        started_at = time.perf_counter()
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            duration_ms = (time.perf_counter() - started_at) * 1000
            try:
                logger.info(
                    "request method=%s path=%s status=%d duration_ms=%.2f",
                    request.method,
                    request.url.path,
                    status_code,
                    duration_ms,
                )
            finally:
                # Restore the context even if a logging handler raises.
                request_id_context.reset(token)
