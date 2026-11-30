from django.urls import path

from . import consumers

websocket_urlpatterns = [
    path("ws/projects/<int:pk>/", consumers.ProjectConsumer.as_asgi()),
    path("ws/notifications/", consumers.NotificationConsumer.as_asgi()),
]
