"""
Unit tests for the Nexdha Chatbot project.

Covers:
    - Models (Conversation, Message)
    - Chat engine intent detection
    - Conversation service (create, auto-title, search, delete)
    - API endpoints (chat, conversations CRUD, search, health check)
"""
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from chatbot.api.models import Conversation, Message
from chatbot.services import conversation_service
from chatbot.services.chat_engine import detect_intent, get_chat_engine


# ======================================================================
# MODEL TESTS
# ======================================================================
class ConversationModelTests(APITestCase):

    def test_conversation_created_with_default_title(self):
        conversation = Conversation.objects.create()
        self.assertEqual(conversation.title, "New Conversation")

    def test_message_belongs_to_conversation(self):
        conversation = Conversation.objects.create(title="Test")
        message = Message.objects.create(
            conversation=conversation, sender=Message.SENDER_USER, message="Hi"
        )
        self.assertEqual(message.conversation, conversation)
        self.assertIn(message, conversation.messages.all())


# ======================================================================
# CHAT ENGINE TESTS
# ======================================================================
class ChatEngineTests(APITestCase):

    def test_greeting_intent_detected(self):
        self.assertEqual(detect_intent("Hello there!"), "greeting")
        self.assertEqual(detect_intent("hi"), "greeting")

    def test_farewell_intent_detected(self):
        self.assertEqual(detect_intent("Goodbye, see you later"), "farewell")

    def test_thanks_intent_detected(self):
        self.assertEqual(detect_intent("Thank you so much"), "thanks")

    def test_business_hours_intent_detected(self):
        self.assertEqual(detect_intent("What are your business hours?"), "business_hours")

    def test_contact_intent_detected(self):
        self.assertEqual(detect_intent("What is your contact number?"), "contact")

    def test_company_faq_intent_detected(self):
        self.assertEqual(detect_intent("Tell me about your company"), "company_faq")

    def test_product_faq_intent_detected(self):
        self.assertEqual(detect_intent("What products do you offer?"), "product_faq")

    def test_unknown_message_falls_back(self):
        self.assertEqual(detect_intent("asdkjqwoieqwe random gibberish 12345"), "fallback")

    def test_engine_returns_nonempty_string(self):
        engine = get_chat_engine()
        reply = engine.generate_response("hello")
        self.assertIsInstance(reply, str)
        self.assertTrue(len(reply) > 0)

    def test_engine_handles_empty_message(self):
        engine = get_chat_engine()
        reply = engine.generate_response("")
        self.assertIsInstance(reply, str)


# ======================================================================
# SERVICE LAYER TESTS
# ======================================================================
class ConversationServiceTests(APITestCase):

    def test_generate_auto_title_short_message(self):
        title = conversation_service.generate_auto_title("Hello there")
        self.assertEqual(title, "Hello there")

    def test_generate_auto_title_truncates_long_message(self):
        long_message = "a" * 100
        title = conversation_service.generate_auto_title(long_message)
        self.assertTrue(title.endswith("..."))
        self.assertLessEqual(len(title), conversation_service.MAX_AUTO_TITLE_LENGTH + 3)

    def test_handle_user_message_creates_conversation_and_messages(self):
        result = conversation_service.handle_user_message("Hello!")
        conversation = Conversation.objects.get(id=result['conversation_id'])
        self.assertEqual(conversation.messages.count(), 2)  # user + bot
        self.assertEqual(conversation.title, "Hello!")

    def test_handle_user_message_reuses_existing_conversation(self):
        first = conversation_service.handle_user_message("Hi")
        second = conversation_service.handle_user_message(
            "Thanks!", conversation_id=first['conversation_id']
        )
        self.assertEqual(first['conversation_id'], second['conversation_id'])
        conversation = Conversation.objects.get(id=first['conversation_id'])
        self.assertEqual(conversation.messages.count(), 4)

    def test_search_conversations_by_title(self):
        conversation_service.handle_user_message("Business hours please")
        results = conversation_service.search_conversations("business")
        self.assertEqual(results.count(), 1)

    def test_delete_conversation_removes_messages(self):
        result = conversation_service.handle_user_message("Hello")
        conversation_id = result['conversation_id']
        conversation_service.delete_conversation(conversation_id)
        self.assertFalse(Conversation.objects.filter(id=conversation_id).exists())
        self.assertFalse(Message.objects.filter(conversation_id=conversation_id).exists())


# ======================================================================
# API ENDPOINT TESTS
# ======================================================================
class HealthCheckAPITests(APITestCase):

    def test_health_check_returns_ok(self):
        response = self.client.get(reverse('health-check'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertEqual(response.data['status'], 'ok')


class ChatAPITests(APITestCase):

    def test_chat_creates_new_conversation(self):
        response = self.client.post(
            reverse('chatbot_api:chat'), {'message': 'Hello'}, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertIn('reply', response.data['data'])
        self.assertIn('conversation_id', response.data['data'])

    def test_chat_requires_message_field(self):
        response = self.client.post(reverse('chatbot_api:chat'), {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data['success'])

    def test_chat_rejects_blank_message(self):
        response = self.client.post(
            reverse('chatbot_api:chat'), {'message': '   '}, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_chat_with_invalid_conversation_id_returns_404(self):
        response = self.client.post(
            reverse('chatbot_api:chat'),
            {'message': 'Hi', 'conversation_id': 9999},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(response.data['success'])


class ConversationAPITests(APITestCase):

    def test_create_conversation(self):
        response = self.client.post(
            reverse('chatbot_api:conversation-list-create'),
            {'title': 'My Conversation'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['data']['title'], 'My Conversation')

    def test_list_conversations_is_paginated(self):
        for i in range(3):
            Conversation.objects.create(title=f"Conversation {i}")

        response = self.client.get(reverse('chatbot_api:conversation-list-create'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertIn('count', response.data)

    def test_get_conversation_detail(self):
        conversation = Conversation.objects.create(title="Detail Test")
        Message.objects.create(
            conversation=conversation, sender=Message.SENDER_USER, message="Hi"
        )
        response = self.client.get(
            reverse('chatbot_api:conversation-detail', args=[conversation.id])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['data']['messages']), 1)

    def test_get_nonexistent_conversation_returns_404(self):
        response = self.client.get(
            reverse('chatbot_api:conversation-detail', args=[99999])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_conversation(self):
        conversation = Conversation.objects.create(title="To Delete")
        response = self.client.delete(
            reverse('chatbot_api:conversation-detail', args=[conversation.id])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Conversation.objects.filter(id=conversation.id).exists())


class SearchAPITests(APITestCase):

    def test_search_requires_query_param(self):
        response = self.client.get(reverse('chatbot_api:conversation-search'))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_search_finds_matching_conversation(self):
        conversation_service.handle_user_message("Tell me about your products")
        response = self.client.get(
            reverse('chatbot_api:conversation-search'), {'query': 'products'}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data['count'], 1)
