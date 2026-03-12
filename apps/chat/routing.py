from django.urls import re_path
from . import consumers
from .call_consumer import CallConsumer

websocket_urlpatterns = [
    # Text chat
    re_path(r'ws/chat/(?P<room_id>[^/]+)/$', consumers.ChatConsumer.as_asgi()),
    # Video/Audio call signaling
    re_path(r'ws/call/(?P<room_id>[^/]+)/$', CallConsumer.as_asgi()),
]