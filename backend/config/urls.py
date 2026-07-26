"""
Root URL configuration for the Nexdha Chatbot project.
"""
from django.contrib import admin
from django.urls import path, include

from chatbot.api.views import HealthCheckView

urlpatterns = [
    path('admin/', admin.site.urls),

    # Health check (kept outside versioning for simplicity of monitoring tools)
    path('health/', HealthCheckView.as_view(), name='health-check'),

    # Versioned API (v1)
    path('api/', include('chatbot.api.urls')),
]
