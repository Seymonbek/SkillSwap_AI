from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import ChatRoom, Message
from apps.users.serializers import UserSerializer


class MessageSerializer(serializers.ModelSerializer):
    sender_detail = UserSerializer(source='sender', read_only=True)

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
    participants = UserSerializer(many=True, read_only=True)
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoom
        fields = ['id', 'name', 'participants', 'last_message', 'unread_count']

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


class FileUploadSerializer(serializers.Serializer):
    """Chat xonasiga fayl yuklash uchun"""
    room_id = serializers.UUIDField()
    file = serializers.FileField()
    message_type = serializers.ChoiceField(choices=['IMAGE', 'FILE', 'AUDIO'], default='FILE')