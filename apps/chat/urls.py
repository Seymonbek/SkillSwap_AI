from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import ChatRoomViewSet, MessageViewSet

router = SimpleRouter()
router.register(r'rooms', ChatRoomViewSet, basename='chatroom')
router.register(r'messages', MessageViewSet, basename='message')

urlpatterns = [
    path('', include(router.urls)),
]