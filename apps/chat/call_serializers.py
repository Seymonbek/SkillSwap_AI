from rest_framework import serializers
from .call_models import VideoCall
from apps.users.serializers import PublicUserSerializer


class VideoCallSerializer(serializers.ModelSerializer):
    """Qo'ng'iroq tarixini ko'rsatish"""
    caller_detail = PublicUserSerializer(source='caller', read_only=True)
    callee_detail = PublicUserSerializer(source='callee', read_only=True)
    duration = serializers.CharField(source='duration_display', read_only=True)
    duration_seconds = serializers.IntegerField(read_only=True)

    class Meta:
        model = VideoCall
        fields = [
            'id', 'caller', 'caller_detail', 'callee', 'callee_detail',
            'room', 'call_type', 'status',
            'started_at', 'ended_at', 'duration', 'duration_seconds',
            'caller_video_enabled', 'caller_audio_enabled',
            'callee_video_enabled', 'callee_audio_enabled',
            'created_at',
        ]
        read_only_fields = [
            'caller', 'status', 'started_at', 'ended_at',
            'caller_video_enabled', 'caller_audio_enabled',
            'callee_video_enabled', 'callee_audio_enabled',
        ]


class CallInitiateSerializer(serializers.Serializer):
    """REST orqali qo'ng'iroq boshlash (ixtiyoriy — WebSocket orqali ham mumkin)"""
    room_id = serializers.UUIDField(help_text="Chat xonasi ID si")
    callee_id = serializers.IntegerField(help_text="Qo'ng'iroq qilinayotgan foydalanuvchi ID si")
    call_type = serializers.ChoiceField(
        choices=['VIDEO', 'AUDIO', 'SCREEN_SHARE'],
        default='VIDEO',
        help_text="Qo'ng'iroq turi"
    )


class ICEServerSerializer(serializers.Serializer):
    """STUN/TURN server konfiguratsiyasi"""
    urls = serializers.ListField(child=serializers.CharField())
    username = serializers.CharField(required=False, allow_blank=True)
    credential = serializers.CharField(required=False, allow_blank=True)
