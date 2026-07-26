"""
Serializers for the Nexdha Chatbot API.

Kept intentionally clean and small:
    - MessageSerializer: read-only representation of a stored message.
    - ConversationSerializer: lightweight, used in list views.
    - ConversationDetailSerializer: includes the full message history.
    - ConversationCreateSerializer: validates conversation creation input.
    - ChatRequestSerializer: validates incoming /api/chat/ payloads.
    - ChatResponseSerializer: shapes the bot's reply for the response.
"""
from rest_framework import serializers

from chatbot.api.models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ['id', 'sender', 'message', 'timestamp']
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer):
    """Lightweight serializer used for conversation list & search views."""

    message_count = serializers.IntegerField(source='messages.count', read_only=True)

    class Meta:
        model = Conversation
        fields = ['id', 'title', 'created_at', 'updated_at', 'message_count']
        read_only_fields = fields


class ConversationDetailSerializer(serializers.ModelSerializer):
    """Full conversation detail, including the ordered message history."""

    messages = MessageSerializer(many=True, read_only=True)

    class Meta:
        model = Conversation
        fields = ['id', 'title', 'created_at', 'updated_at', 'messages']
        read_only_fields = fields


class ConversationCreateSerializer(serializers.ModelSerializer):
    """Used only for validating POST /api/conversations/ input."""

    title = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
    )

    class Meta:
        model = Conversation
        fields = ['title']

    def validate_title(self, value):
        return value.strip() if value else value


class ChatRequestSerializer(serializers.Serializer):
    """Validates the incoming payload for POST /api/chat/."""

    message = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=2000,
        error_messages={
            'blank': 'Message cannot be empty.',
            'required': 'The "message" field is required.',
        },
    )
    conversation_id = serializers.IntegerField(required=False, allow_null=True)

    def validate_message(self, value):
        if not value.strip():
            raise serializers.ValidationError("Message cannot be empty or just whitespace.")
        return value


class ChatResponseSerializer(serializers.Serializer):
    """Shapes the response returned by POST /api/chat/."""

    conversation_id = serializers.IntegerField()
    conversation_title = serializers.CharField()
    reply = serializers.CharField()
    timestamp = serializers.DateTimeField()
