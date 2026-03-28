import json

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models import F, Max
from django.db.models.functions import Coalesce
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets, permissions, status, parsers, mixins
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
        return (
            ChatRoom.objects.filter(participants=self.request.user)
            .annotate(
                latest_activity=Coalesce(Max('messages__created_at'), F('created_at'))
            )
            .prefetch_related(
                'participants',
                'messages__sender',
            )
            .order_by('-latest_activity', '-created_at')
            .distinct()
        )

    def _extract_participant_ids(self, data):
        def _normalize(values):
            if values in (None, ''):
                return []

            if isinstance(values, str):
                stripped = values.strip()
                if stripped.startswith('[') and stripped.endswith(']'):
                    try:
                        parsed = json.loads(stripped)
                    except json.JSONDecodeError:
                        parsed = [values]
                    values = parsed
                else:
                    values = [values]

            if isinstance(values, (int,)):
                values = [values]

            normalized = []
            for value in values:
                if value in (None, ''):
                    continue
                normalized.append(value)
            return normalized

        list_aliases = ('participant_ids', 'participants', 'user_ids')
        scalar_aliases = ('participant', 'participant_id', 'user_id', 'user', 'callee', 'target_user_id')

        for field in list_aliases:
            if field not in data:
                continue

            if hasattr(data, 'getlist'):
                values = data.getlist(field)
            else:
                values = data.get(field, [])

            return _normalize(values)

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

        payload_serializer = FileUploadSerializer(data=request.data)
        payload_serializer.is_valid(raise_exception=True)
        validated = payload_serializer.validated_data
        file = validated['file']
        message_type = validated.get('message_type', 'FILE')
        room_id = validated.get('room_id')

        if room_id and str(room.id) != str(room_id):
            return Response(
                {"room_id": "URL dagi xona va yuborilgan room_id mos emas."},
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

        broadcast_chat_message(message)

        return Response(
            MessageSerializer(message, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED
        )


@extend_schema_view(
    list=extend_schema(tags=['5. MULOQOT: Tarix (History)']),
    retrieve=extend_schema(tags=['5. MULOQOT: Tarix (History)']),
)
class MessageViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Message.objects.select_related('sender', 'room').all()
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        queryset = Message.objects.filter(
            room__participants=self.request.user
        ).select_related('sender', 'room').order_by('created_at')

        room_id = self.request.query_params.get('room_id')
        if room_id:
            return queryset.filter(room_id=room_id)
        return queryset

    def perform_create(self, serializer):
        message = serializer.save(sender=self.request.user)
        broadcast_chat_message(message)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        response_serializer = self.get_serializer(serializer.instance)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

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
        unread_messages = list(
            Message.objects.filter(
                room_id=room_id,
                is_read=False
            )
            .exclude(sender=request.user)
            .values_list('id', flat=True)
        )

        read_timestamp = timezone.now()

        count = Message.objects.filter(
            room_id=room_id,
            is_read=False
        ).exclude(sender=request.user).update(
            is_read=True,
            read_at=read_timestamp
        )

        if unread_messages:
            channel_layer = get_channel_layer()
            for message_id in unread_messages:
                async_to_sync(channel_layer.group_send)(
                    f"chat_{room_id}",
                    {
                        'type': 'read_receipt',
                        'message_id': str(message_id),
                        'reader_id': request.user.id,
                        'reader_email': request.user.email,
                        'read_at': read_timestamp.isoformat(),
                    }
                )

        return Response(
            {
                "message": f"{count} ta xabar o'qildi deb belgilandi.",
                "updated_message_ids": [str(message_id) for message_id in unread_messages],
            },
            status=status.HTTP_200_OK
        )


def _build_chat_message_event(message):
    avatar_url = None
    if getattr(message.sender, 'avatar', None):
        avatar_url = message.sender.avatar.url

    file_url = message.file.url if message.file else None
    file_name = message.file.name.split('/')[-1] if message.file else None

    return {
        'type': 'chat_message',
        'message_id': str(message.id),
        'room_id': str(message.room_id),
        'message': message.content,
        'content': message.content,
        'message_type': message.message_type,
        'file_url': file_url,
        'file_name': file_name,
        'sender_email': message.sender.email,
        'sender_id': message.sender.id,
        'sender_detail': {
            'id': message.sender.id,
            'first_name': message.sender.first_name,
            'last_name': message.sender.last_name,
            'avatar_url': avatar_url,
        },
        'created_at': message.created_at.isoformat(),
    }


def broadcast_chat_message(message):
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        f"chat_{message.room_id}",
        _build_chat_message_event(message)
    )
