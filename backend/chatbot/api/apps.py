from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'chatbot.api'
    label = 'chatbot_api'
    verbose_name = 'Nexdha Chatbot API'
