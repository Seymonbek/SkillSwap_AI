from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets, permissions, status, parsers
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import ChatRoom, Message
from .serializers import ChatRoomSerializer, MessageSerializer, FileUploadSerializer
from apps.common.pagination import StandardResultsSetPagination


@extend_schema_view(
    list=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    create=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    retrieve=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    update=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
    destroy=extend_schema(tags=['5. MULOQOT: Xonalar (Chat Rooms)']),
)
class ChatRoomViewSet(viewsets.ModelViewSet):
    serializer_class = ChatRoomSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ChatRoom.objects.none()
        # Faqat o'zim a'zo bo'lgan xonalar
        return ChatRoom.objects.filter(participants=self.request.user).prefetch_related(
            'participants',
            'messages__sender',
        ).order_by('-created_at')

    def _extract_participant_ids(self, data):
        list_aliases = ('participant_ids', 'participants')
        scalar_aliases = ('participant', 'user_id', 'user', 'callee')

        for field in list_aliases:
            if field not in data:
                continue

            if hasattr(data, 'getlist'):
                values = data.getlist(field)
            else:
                values = data.get(field, [])

            if isinstance(values, (str, int)):
                values = [values]

            return [value for value in values if value not in (None, '')]

        for field in scalar_aliases:
            value = data.get(field)
            if value not in (None, ''):
                return [value]

        return []

    def create(self, request, *args, **kwargs):
        payload = request.data.copy()
        payload['participant_ids'] = self._extract_participant_ids(request.data)
        serializer = self.get_serializer(data=payload)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def perform_create(self, serializer):
        """Serializer create logikasi participants ni o'zi boshqaradi."""
        serializer.save()

    @extend_schema(
        summary="Chat xonasiga fayl yuborish",
        request=FileUploadSerializer,
        responses={201: MessageSerializer},
        tags=['5. MULOQOT: Xonalar (Chat Rooms)']
    )
    @action(
        detail=True, methods=['post'], url_path='upload-file',
        parser_classes=[parsers.MultiPartParser, parsers.FormParser]
    )
    def upload_file(self, request, pk=None):
        """
        Chat xonasiga rasm, fayl yoki audio yuklash.
        WebSocket orqali emas, REST API orqali yuklanadi.
        """
        room = self.get_object()

        # User shu xonada a'zomi tekshirish
        if not room.participants.filter(id=request.user.id).exists():
            return Response(
                {"error": "Siz bu xonaga a'zo emassiz."},
                status=status.HTTP_403_FORBIDDEN
            )

        file = request.FILES.get('file')
        message_type = request.data.get('message_type', 'FILE')

        if not file:
            return Response(
                {"error": "Fayl yuklanmadi."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Xabar yaratish
        message = Message.objects.create(
            room=room,
            sender=request.user,
            content=file.name,
            message_type=message_type,
            file=file
        )

        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED
        )


@extend_schema_view(
    list=extend_schema(tags=['5. MULOQOT: Tarix (History)']),
    retrieve=extend_schema(tags=['5. MULOQOT: Tarix (History)']),
)
class MessageViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Message.objects.all()
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        # URL dan room_id ni olib, shu xonadagi xabarlarni qaytaramiz
        room_id = self.request.query_params.get('room_id')
        if room_id:
            # Xavfsizlik: User shu xonada bormi?
            if ChatRoom.objects.filter(id=room_id, participants=self.request.user).exists():
                return Message.objects.filter(room_id=room_id).select_related('sender', 'room').order_by('created_at')
        return Message.objects.none()

    @extend_schema(
        summary="Xonaning barcha xabarlarini o'qildi deb belgilash",
        tags=['5. MULOQOT: Tarix (History)']
    )
    @action(detail=False, methods=['post'], url_path='mark-read')
    def mark_read(self, request):
        """
        room_id parametri bo'yicha berilgan xonadagi barcha xabarlarni o'qildi qilish.
        POST /api/v1/chat/messages/mark-read/?room_id=UUID
        """
        room_id = request.query_params.get('room_id')
        if not room_id:
            return Response(
                {"error": "room_id parametri kerak."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Xavfsizlik: User shu xonada bormi?
        if not ChatRoom.objects.filter(id=room_id, participants=request.user).exists():
            return Response(
                {"error": "Siz bu xonaga a'zo emassiz."},
                status=status.HTTP_403_FORBIDDEN
            )

        # Faqat boshqa userlarning xabarlarini o'qildi qilish
        count = Message.objects.filter(
            room_id=room_id,
            is_read=False
        ).exclude(sender=request.user).update(
            is_read=True,
            read_at=timezone.now()
        )

        return Response(
            {"message": f"{count} ta xabar o'qildi deb belgilandi."},
            status=status.HTTP_200_OK
        )
