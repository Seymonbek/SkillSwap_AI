from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import ChatRoom, Message
from apps.users.serializers import PublicUserSerializer


class MessageSerializer(serializers.ModelSerializer):
    sender_detail = PublicUserSerializer(source='sender', read_only=True)

    class Meta:
        model = Message
        fields = [
            'id', 'room', 'sender', 'sender_detail',
            'content', 'message_type', 'file',
            'is_read', 'read_at', 'created_at'
        ]
        read_only_fields = ['sender', 'is_read', 'read_at']


class ChatRoomSerializer(serializers.ModelSerializer):
    last_message = serializers.SerializerMethodField()
    participants = PublicUserSerializer(many=True, read_only=True)
    unread_count = serializers.SerializerMethodField()
    
    # 🔥 YANGI: Avatar URL
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoom
        fields = [
            'id', 'name', 'participants', 'last_message', 'unread_count',
            'is_group', 'avatar', 'avatar_url', 'can_add_participants', 'created_at'
        ]

    @extend_schema_field(MessageSerializer)
    def get_last_message(self, obj):
        last_msg = obj.messages.last()
        if last_msg:
            return MessageSerializer(last_msg).data
        return None

    @extend_schema_field(serializers.IntegerField)
    def get_unread_count(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.unread_count_for(request.user)
        return 0
        
    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_avatar_url(self, obj):
        if obj.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.avatar.url)
        return None


class FileUploadSerializer(serializers.Serializer):
    """Chat xonasiga fayl yuklash uchun"""
    room_id = serializers.UUIDField()
    file = serializers.FileField()
    message_type = serializers.ChoiceField(choices=['IMAGE', 'FILE', 'AUDIO'], default='FILE')
