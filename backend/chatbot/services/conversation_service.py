"""
conversation_service.py
========================

Service layer responsible for all business logic around
Conversations and Messages. Views should never talk to the ORM
directly for anything beyond simple reads — they should call into
this service so the logic stays reusable, testable, and independent
of the HTTP layer.

Responsibilities:
    - Create conversations (with auto-generated titles)
    - Fetch conversations / messages
    - Store user & bot messages
    - Orchestrate a full "send message -> get bot reply" flow
    - Search conversations by title or message content
    - Delete conversations
"""

from typing import Optional

from django.db.models import Q

from chatbot.api.models import Conversation, Message
from chatbot.exceptions import ConversationNotFoundError, ChatEngineError
from chatbot.services.chat_engine import get_chat_engine
from chatbot.services.logger import get_logger

logger = get_logger('conversation_service')

MAX_AUTO_TITLE_LENGTH = 50


def generate_auto_title(first_message: str) -> str:
    """
    Build a short, human-friendly conversation title from the first
    user message, e.g. "Hello, what are your business hours?" ->
    "Hello, what are your business hours?" (truncated with ellipsis
    if too long).
    """
    cleaned = " ".join(first_message.strip().split())
    if not cleaned:
        return "New Conversation"
    if len(cleaned) <= MAX_AUTO_TITLE_LENGTH:
        return cleaned
    return cleaned[:MAX_AUTO_TITLE_LENGTH].rstrip() + "..."


def create_conversation(title: Optional[str] = None) -> Conversation:
    """Create a new, empty conversation. Title defaults to a placeholder
    that gets replaced automatically once the first message arrives."""
    conversation = Conversation.objects.create(title=title or "New Conversation")
    logger.info("Created conversation #%s", conversation.id)
    return conversation


def get_conversation(conversation_id: int) -> Conversation:
    """Fetch a single conversation or raise ConversationNotFoundError."""
    try:
        return Conversation.objects.get(id=conversation_id)
    except Conversation.DoesNotExist:
        raise ConversationNotFoundError(
            f"Conversation with id {conversation_id} does not exist."
        )


def list_conversations():
    """Return all conversations, most recently updated first."""
    return Conversation.objects.all().order_by('-updated_at')


def delete_conversation(conversation_id: int) -> None:
    """Delete a conversation (and its messages, via cascade)."""
    conversation = get_conversation(conversation_id)
    logger.info("Deleting conversation #%s", conversation_id)
    conversation.delete()


def search_conversations(query: str):
    """
    Search conversations by title OR by the content of any message
    inside them. Returns a distinct, ordered queryset.
    """
    if not query or not query.strip():
        return Conversation.objects.none()

    return (
        Conversation.objects
        .filter(Q(title__icontains=query) | Q(messages__message__icontains=query))
        .distinct()
        .order_by('-updated_at')
    )


def add_message(conversation: Conversation, sender: str, text: str) -> Message:
    """Persist a single message (from 'user' or 'bot') to a conversation."""
    message = Message.objects.create(
        conversation=conversation,
        sender=sender,
        message=text,
    )
    # Touch conversation.updated_at
    conversation.save(update_fields=['updated_at'])
    return message


def handle_user_message(
    user_message: str,
    conversation_id: Optional[int] = None,
) -> dict:
    """
    Full orchestration for the /api/chat/ endpoint:

        1. Get or create the conversation.
        2. Auto-title the conversation if this is its first message.
        3. Store the user's message.
        4. Generate a bot reply using the chat engine (pluggable).
        5. Store the bot's reply.
        6. Return a dict ready to be serialized in the response.

    Raises:
        ConversationNotFoundError: if conversation_id was given but
            doesn't exist.
        ChatEngineError: if the underlying chat engine fails.
    """
    if conversation_id is not None:
        conversation = get_conversation(conversation_id)
    else:
        conversation = create_conversation()

    is_first_message = not conversation.messages.exists()

    # 1. Store user message
    add_message(conversation, Message.SENDER_USER, user_message)

    # 2. Auto-title on first message
    if is_first_message:
        conversation.title = generate_auto_title(user_message)
        conversation.save(update_fields=['title'])

    # 3. Generate bot reply via the (currently rule-based) chat engine
    try:
        engine = get_chat_engine()
        bot_reply_text = engine.generate_response(user_message)
    except Exception as exc:  # noqa: BLE001 - convert any engine failure
        logger.exception("Chat engine failed to generate a response.")
        raise ChatEngineError(str(exc)) from exc

    # 4. Store bot reply
    bot_message = add_message(conversation, Message.SENDER_BOT, bot_reply_text)

    logger.info(
        "Conversation #%s: user message handled, bot replied.", conversation.id
    )

    return {
        'conversation_id': conversation.id,
        'conversation_title': conversation.title,
        'reply': bot_message.message,
        'timestamp': bot_message.timestamp,
    }
