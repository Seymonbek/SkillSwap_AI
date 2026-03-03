from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import ChatRoom, Message
from apps.users.serializers import UserSerializer

class MessageSerializer(serializers.ModelSerializer):
    sender_detail = UserSerializer(source='sender' ,read_only=True)

    class Meta:
        model = Message
        fields = ['id', 'room', 'sender', 'sender_detail', 'content', 'is_read', 'created_at']

class ChatRoomSerializer(serializers.ModelSerializer):
    # So'ngi xabarni ko'rsatish (Telegramdagi kabi)
    last_message = serializers.SerializerMethodField()
    participants = UserSerializer(many=True, read_only=True)

    class Meta:
        model = ChatRoom
        fields = ['id', 'name', 'participants', 'contract', 'last_message']

    @extend_schema_field(MessageSerializer)
    def get_last_message(self, obj):
        last_msg = obj.messages.last()
        if last_msg:
            return MessageSerializer(last_msg).data
        return None