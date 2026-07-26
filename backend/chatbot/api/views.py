"""
Views for the Nexdha Chatbot API.

Thin controllers only: validation happens in serializers, business
logic happens in the service layer (chatbot.services.*). Views just
wire the two together and shape the HTTP response.
"""
import logging

from django.conf import settings
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from chatbot.api.serializers import (
    ChatRequestSerializer,
    ChatResponseSerializer,
    ConversationCreateSerializer,
    ConversationDetailSerializer,
    ConversationSerializer,
)
from chatbot.services import conversation_service

logger = logging.getLogger('chatbot')


class StandardResultsSetPagination(PageNumberPagination):
    """Consistent pagination used across list/search endpoints."""
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response({
            'success': True,
            'count': self.page.paginator.count,
            'next': self.get_next_link(),
            'previous': self.get_previous_link(),
            'results': data,
        })


# ======================================================================
# HEALTH CHECK
# ======================================================================
class HealthCheckView(APIView):
    """
    GET /health/

    Simple, dependency-free health check endpoint used by monitoring
    tools / load balancers / CI pipelines to confirm the service is up.
    """

    def get(self, request):
        return Response(
            {
                'success': True,
                'status': 'ok',
                'service': 'Nexdha Chatbot API',
                'version': getattr(settings, 'API_VERSION', 'v1'),
            },
            status=status.HTTP_200_OK,
        )


# ======================================================================
# CHAT
# ======================================================================
class ChatView(APIView):
    """
    POST /api/chat/

    Body:
        {
            "message": "Hello",
            "conversation_id": 1   # optional - omit to start a new conversation
        }

    Response:
        {
            "success": true,
            "data": {
                "conversation_id": 1,
                "conversation_title": "Hello",
                "reply": "Hello! Welcome to Nexdha...",
                "timestamp": "2026-01-01T10:00:00Z"
            }
        }
    """

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        validated = serializer.validated_data
        message_text = validated['message']
        conversation_id = validated.get('conversation_id')

        result = conversation_service.handle_user_message(
            user_message=message_text,
            conversation_id=conversation_id,
        )

        response_serializer = ChatResponseSerializer(result)
        return Response(
            {'success': True, 'data': response_serializer.data},
            status=status.HTTP_200_OK,
        )


# ======================================================================
# CONVERSATIONS: LIST + CREATE
# ======================================================================
class ConversationListCreateView(generics.GenericAPIView):
    """
    GET  /api/conversations/   -> paginated list of all conversations
    POST /api/conversations/   -> create a new (empty) conversation
    """
    pagination_class = StandardResultsSetPagination
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return conversation_service.list_conversations()

    def get(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def post(self, request):
        create_serializer = ConversationCreateSerializer(data=request.data)
        create_serializer.is_valid(raise_exception=True)

        title = create_serializer.validated_data.get('title') or None
        conversation = conversation_service.create_conversation(title=title)

        output_serializer = ConversationDetailSerializer(conversation)
        return Response(
            {'success': True, 'data': output_serializer.data},
            status=status.HTTP_201_CREATED,
        )


# ======================================================================
# CONVERSATIONS: RETRIEVE + DELETE
# ======================================================================
class ConversationDetailView(APIView):
    """
    GET    /api/conversations/<id>/   -> full conversation + message history
    DELETE /api/conversations/<id>/   -> delete a conversation
    """

    def get(self, request, pk):
        conversation = conversation_service.get_conversation(pk)
        serializer = ConversationDetailSerializer(conversation)
        return Response({'success': True, 'data': serializer.data}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        conversation_service.delete_conversation(pk)
        return Response(
            {'success': True, 'message': f'Conversation {pk} deleted successfully.'},
            status=status.HTTP_200_OK,
        )


# ======================================================================
# SEARCH
# ======================================================================
class ConversationSearchView(generics.GenericAPIView):
    """
    GET /api/search/?query=hello

    Searches conversation titles AND message contents.
    """
    pagination_class = StandardResultsSetPagination
    serializer_class = ConversationSerializer

    def get(self, request):
        query = request.query_params.get('query', '').strip()

        if not query:
            return Response(
                {
                    'success': False,
                    'error': 'ValidationError',
                    'message': 'Query parameter "query" is required and cannot be empty.',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = conversation_service.search_conversations(query)
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        paginated_response = self.get_paginated_response(serializer.data)
        paginated_response.data['query'] = query
        return paginated_response
