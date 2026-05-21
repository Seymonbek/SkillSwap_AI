from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .call_models import VideoCall
from apps.users.serializers import PublicUserSerializer


class VideoCallSerializer(serializers.ModelSerializer):
    """Qo'ng'iroq tarixini ko'rsatish"""
    caller_detail = PublicUserSerializer(source='caller', read_only=True)
    callee_detail = PublicUserSerializer(source='callee', read_only=True)
    duration = serializers.CharField(source='duration_display', read_only=True)
    duration_seconds = serializers.IntegerField(read_only=True)
    room_name = serializers.CharField(source='room.name', read_only=True)
    participant_name = serializers.SerializerMethodField()
    participant_id = serializers.SerializerMethodField()

    class Meta:
        model = VideoCall
        fields = [
            'id', 'caller', 'caller_detail', 'callee', 'callee_detail',
            'room', 'room_name', 'participant_name', 'participant_id', 'call_type', 'status',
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

    @extend_schema_field(serializers.CharField())
    def get_participant_name(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return obj.callee.get_full_name() or obj.callee.email

        other_user = obj.callee if obj.caller_id == request.user.id else obj.caller
        return other_user.get_full_name() or other_user.email

    @extend_schema_field(serializers.IntegerField())
    def get_participant_id(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return obj.callee_id

        return obj.callee_id if obj.caller_id == request.user.id else obj.caller_id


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
