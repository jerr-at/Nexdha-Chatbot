"""
Custom exception handling for the Nexdha Chatbot API.

This module provides a single, consistent JSON error response format
for every error raised anywhere in the API layer, whether it comes
from DRF itself (validation errors, 404s, etc.) or from custom
exceptions raised inside the service layer.
"""
import logging

from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger('chatbot')


class ChatEngineError(Exception):
    """Raised when the rule-based (or future AI) chat engine fails."""
    pass


class ConversationNotFoundError(Exception):
    """Raised when a requested conversation does not exist."""
    pass


def custom_exception_handler(exc, context):
    """
    Central place where every exception raised in a view is converted
    into a clean, predictable JSON response:

    {
        "success": false,
        "error": "<error type>",
        "message": "<human readable message>",
        "details": { ... optional field-level errors ... }
    }
    """
    # Let DRF build its default response first (handles ValidationError,
    # NotFound, PermissionDenied, etc.)
    response = exception_handler(exc, context)

    if response is not None:
        error_payload = {
            'success': False,
            'error': exc.__class__.__name__,
            'message': _extract_message(response.data),
            'details': response.data,
        }
        logger.error(
            "API error [%s]: %s", exc.__class__.__name__, error_payload['message']
        )
        response.data = error_payload
        return response

    # Handle our own custom exceptions that DRF doesn't know about.
    if isinstance(exc, ConversationNotFoundError):
        logger.warning("ConversationNotFoundError: %s", str(exc))
        return Response(
            {
                'success': False,
                'error': 'ConversationNotFoundError',
                'message': str(exc) or 'Conversation not found.',
                'details': None,
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    if isinstance(exc, ChatEngineError):
        logger.error("ChatEngineError: %s", str(exc))
        return Response(
            {
                'success': False,
                'error': 'ChatEngineError',
                'message': str(exc) or 'The chat engine failed to generate a response.',
                'details': None,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # Anything else: unhandled/unexpected exception -> generic 500.
    logger.exception("Unhandled exception occurred: %s", str(exc))
    return Response(
        {
            'success': False,
            'error': 'InternalServerError',
            'message': 'An unexpected error occurred. Please try again later.',
            'details': None,
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def _extract_message(data):
    """Best-effort extraction of a single readable message from DRF error data."""
    if isinstance(data, dict):
        if 'detail' in data:
            return str(data['detail'])
        # Field-level validation errors, e.g. {"message": ["This field is required."]}
        try:
            first_key = next(iter(data))
            value = data[first_key]
            if isinstance(value, list) and value:
                return f"{first_key}: {value[0]}"
            return f"{first_key}: {value}"
        except StopIteration:
            return 'An error occurred.'
    if isinstance(data, list) and data:
        return str(data[0])
    return str(data)
