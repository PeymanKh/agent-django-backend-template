import logging
import time
import uuid

from common.logging import request_id_context

logger = logging.getLogger("app.request")


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.request_id = request_id
        token = request_id_context.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            request_id_context.reset(token)

        response["X-Request-ID"] = request_id
        return response


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started_at = time.monotonic()
        response = self.get_response(request)
        duration_ms = round((time.monotonic() - started_at) * 1000, 2)
        user = getattr(request, "user", None)

        logger.info(
            "request_completed",
            extra={
                "method": request.method,
                "path": request.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "user_id": getattr(user, "id", None) if getattr(user, "is_authenticated", False) else None,
            },
        )
        return response
