from django.conf import settings
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .call_models import VideoCall
from .call_serializers import VideoCallSerializer, ICEServerSerializer
from .models import ChatRoom


@extend_schema_view(
    list=extend_schema(tags=['5. MULOQOT: Video/Audio Qo\'ng\'iroqlar']),
    retrieve=extend_schema(tags=['5. MULOQOT: Video/Audio Qo\'ng\'iroqlar']),
)
class VideoCallViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Qo'ng'iroq tarixi va boshqaruvi.
    """
    serializer_class = VideoCallSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return VideoCall.objects.none()
        from django.db.models import Q
        return VideoCall.objects.filter(
            Q(caller=self.request.user) | Q(callee=self.request.user)
        ).select_related('caller', 'callee', 'room')

    @extend_schema(
        summary="STUN/TURN server konfiguratsiyasini olish",
        responses={200: ICEServerSerializer(many=True)},
        tags=['5. MULOQOT: Video/Audio Qo\'ng\'iroqlar']
    )
    @action(detail=False, methods=['get'], url_path='ice-servers')
    def ice_servers(self, request):
        """
        Frontend uchun STUN/TURN server ro'yxatini qaytaradi.
        WebRTC peer ulanishni o'rnatish uchun kerak.
        """
        servers = [
            # Google STUN serverlari (BEPUL)
            {
                "urls": [
                    "stun:stun.l.google.com:19302",
                    "stun:stun1.l.google.com:19302",
                    "stun:stun2.l.google.com:19302",
                    "stun:stun3.l.google.com:19302",
                ],
                "username": "",
                "credential": ""
            },
        ]

        # Agar TURN server sozlangan bo'lsa, qo'shamiz
        turn_url = getattr(settings, 'TURN_SERVER_URL', None)
        turn_username = getattr(settings, 'TURN_USERNAME', None)
        turn_credential = getattr(settings, 'TURN_CREDENTIAL', None)

        if turn_url:
            servers.append({
                "urls": [turn_url],
                "username": turn_username or "",
                "credential": turn_credential or ""
            })

        return Response(servers, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Faol qo'ng'iroqni tekshirish",
        responses={200: VideoCallSerializer},
        tags=['5. MULOQOT: Video/Audio Qo\'ng\'iroqlar']
    )
    @action(detail=False, methods=['get'], url_path='active')
    def active_call(self, request):
        """
        Foydalanuvchining hozirda faol (RINGING yoki ACTIVE) qo'ng'iroqi bormi tekshiradi.
        Frontendda sahifa yangilanga yoki qayta ochilganda kerak.
        """
        from django.db.models import Q
        active = VideoCall.objects.filter(
            Q(caller=request.user) | Q(callee=request.user),
            status__in=['RINGING', 'ACTIVE']
        ).select_related('caller', 'callee', 'room').first()

        if active:
            return Response(VideoCallSerializer(active).data)

        return Response(
            {"message": "Faol qo'ng'iroq yo'q."},
            status=status.HTTP_200_OK
        )

    @extend_schema(
        summary="Qo'ng'iroq tarixi (aniq bir chat xonasi uchun)",
        responses={200: VideoCallSerializer(many=True)},
        tags=['5. MULOQOT: Video/Audio Qo\'ng\'iroqlar']
    )
    @action(detail=False, methods=['get'], url_path='room-history')
    def room_history(self, request):
        """
        Aniq bir chat xonasidagi qo'ng'iroq tarixi.
        GET /api/v1/chat/calls/room-history/?room_id=UUID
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

        calls = self.get_queryset().filter(room_id=room_id)
        return Response(VideoCallSerializer(calls, many=True).data)
