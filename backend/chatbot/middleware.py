"""
Custom middleware for the Nexdha Chatbot project.

RequestLoggingMiddleware logs every incoming request and outgoing
response (method, path, status code, and processing time) using the
project's configured logger. This is useful for debugging and for
monitoring API usage during development and in production.
"""
import logging
import time

logger = logging.getLogger('chatbot')


class RequestLoggingMiddleware:
    """Logs basic information about every request/response cycle."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.time()

        response = self.get_response(request)

        duration_ms = round((time.time() - start_time) * 1000, 2)

        logger.info(
            "%s %s -> %s (%sms)",
            request.method,
            request.get_full_path(),
            response.status_code,
            duration_ms,
        )

        return response
