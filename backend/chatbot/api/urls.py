"""
URL routes for the Nexdha Chatbot API (version 1).

Mounted at /api/ by config/urls.py, so the final routes are:

    POST   /api/chat/
    POST   /api/conversations/
    GET    /api/conversations/
    GET    /api/conversations/<id>/
    DELETE /api/conversations/<id>/
    GET    /api/search/?query=...
"""
from django.urls import path

from chatbot.api.views import (
    ChatView,
    ConversationDetailView,
    ConversationListCreateView,
    ConversationSearchView,
)

app_name = 'chatbot_api'

urlpatterns = [
    path('chat/', ChatView.as_view(), name='chat'),
    path('conversations/', ConversationListCreateView.as_view(), name='conversation-list-create'),
    path('conversations/<int:pk>/', ConversationDetailView.as_view(), name='conversation-detail'),
    path('search/', ConversationSearchView.as_view(), name='conversation-search'),
]
