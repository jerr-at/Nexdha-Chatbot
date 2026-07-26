"""
Centralized logger factory for the Nexdha Chatbot service layer.

Using a single helper keeps logger naming consistent across
services (chat_engine, conversation_service, and any future
services such as an AI-powered engine) and makes it trivial to
change logging behavior project-wide in one place.
"""
import logging


def get_logger(name: str) -> logging.Logger:
    """
    Return a logger namespaced under 'chatbot.<name>' so all
    chatbot-related logs share the 'chatbot' logger configuration
    defined in settings.LOGGING, while still being individually
    identifiable in log output.
    """
    return logging.getLogger(f'chatbot.{name}')
