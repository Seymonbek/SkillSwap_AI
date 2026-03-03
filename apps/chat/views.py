from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets, permissions
from .models import ChatRoom, Message
from .serializers import ChatRoomSerializer, MessageSerializer


@extend_schema_view(
    list=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    create=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    retrieve=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    update=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    destroy=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
)
class ChatRoomViewSet(viewsets.ModelViewSet):
    queryset = ChatRoom.objects.all()
    serializer_class = ChatRoomSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Faqat o'zim a'zo bo'lgan xonalar
        return ChatRoom.objects.filter(participants=self.request.user)

@extend_schema_view(
    list=extend_schema(tags=['5. MULOQOT: Tarix (History)']),
    retrieve=extend_schema(tags=['5. MULOQOT: Tarix (History)']),
)

class MessageViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Message.objects.all()
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # URL dan room_id ni olib, shu xonadagi xabarlarni qaytaramiz
        room_id = self.request.query_params.get('room_id')
        if room_id:
            # Xavfsizlik: User shu xonada bormi?
            if ChatRoom.objects.filter(id=room_id, participants=self.request.user).exists():
                return Message.objects.filter(room_id=room_id).order_by('created_at')
        return Message.objects.none()