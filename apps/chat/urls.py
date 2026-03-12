from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import ChatRoomViewSet, MessageViewSet
from .call_views import VideoCallViewSet

router = SimpleRouter()
router.register(r'rooms', ChatRoomViewSet, basename='chatroom')
router.register(r'messages', MessageViewSet, basename='message')
router.register(r'calls', VideoCallViewSet, basename='videocall')

urlpatterns = [
    path('', include(router.urls)),
]