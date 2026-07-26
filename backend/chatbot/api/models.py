"""
Database models for the Nexdha Chatbot.

Conversation
------------
Represents a single chat session/thread. Its title is auto-generated
from the first user message unless explicitly provided.

Message
-------
An individual message within a conversation, sent either by the
'user' or the 'bot'.
"""
from django.db import models


class Conversation(models.Model):
    """A chat session containing an ordered sequence of messages."""

    title = models.CharField(
        max_length=255,
        default="New Conversation",
        help_text="Auto-generated from the first message, or set explicitly.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"Conversation #{self.id} - {self.title}"


class Message(models.Model):
    """A single message inside a Conversation."""

    SENDER_USER = 'user'
    SENDER_BOT = 'bot'
    SENDER_CHOICES = [
        (SENDER_USER, 'User'),
        (SENDER_BOT, 'Bot'),
    ]

    conversation = models.ForeignKey(
        Conversation,
        related_name='messages',
        on_delete=models.CASCADE,
    )
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        preview = (self.message[:40] + '...') if len(self.message) > 40 else self.message
        return f"[{self.sender}] {preview}"
