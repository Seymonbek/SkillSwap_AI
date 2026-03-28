from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from django.contrib.auth import get_user_model
from .models import ChatRoom, Message
from apps.users.serializers import PublicUserSerializer

User = get_user_model()


class MessageSerializer(serializers.ModelSerializer):
    sender_detail = PublicUserSerializer(source='sender', read_only=True)
    file_name = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            'id', 'room', 'sender', 'sender_detail',
            'content', 'message_type', 'file', 'file_name',
            'is_read', 'read_at', 'created_at'
        ]
        read_only_fields = ['sender', 'is_read', 'read_at', 'file_name']

    def validate_room(self, value):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            if not value.participants.filter(id=request.user.id).exists():
                raise serializers.ValidationError("Siz bu xonaga a'zo emassiz.")
        return value

    def validate(self, attrs):
        if not attrs.get('content', '').strip() and not attrs.get('file'):
            raise serializers.ValidationError({
                'content': "Bo'sh xabar yuborib bo'lmaydi."
            })
        return attrs

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_file_name(self, obj):
        if obj.file:
            return obj.file.name.split('/')[-1]
        return None


class ChatRoomSerializer(serializers.ModelSerializer):
    last_message = serializers.SerializerMethodField()
    participants = PublicUserSerializer(many=True, read_only=True)
    unread_count = serializers.SerializerMethodField()
    participant_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        write_only=True,
        required=False,
        allow_empty=True,
    )
    
    # 🔥 YANGI: Avatar URL
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoom
        fields = [
            'id', 'name', 'participants', 'last_message', 'unread_count',
            'is_group', 'avatar', 'avatar_url', 'can_add_participants', 'participant_ids', 'created_at'
        ]

    def validate_participant_ids(self, value):
        unique_ids = []
        for participant_id in value:
            if participant_id not in unique_ids:
                unique_ids.append(participant_id)
        return unique_ids

    def validate(self, attrs):
        request = self.context.get('request')
        participant_ids = attrs.get('participant_ids', [])

        if request and request.user.is_authenticated:
            participant_ids = [item for item in participant_ids if item != request.user.id]
            attrs['participant_ids'] = participant_ids

        if self.instance is None:
            is_group = attrs.get('is_group', False)
            if is_group and not participant_ids:
                raise serializers.ValidationError({
                    'participant_ids': "Guruh chat uchun kamida bitta foydalanuvchi kiriting."
                })
            if not is_group and len(participant_ids) != 1:
                raise serializers.ValidationError({
                    'participant_ids': "Direct chat uchun aynan bitta foydalanuvchi yuboring."
                })

        return attrs

    def create(self, validated_data):
        participant_ids = validated_data.pop('participant_ids', [])
        request = self.context['request']
        participants = list(User.objects.filter(id__in=participant_ids))
        found_ids = {user.id for user in participants}
        missing_ids = [participant_id for participant_id in participant_ids if participant_id not in found_ids]
        if missing_ids:
            raise serializers.ValidationError({
                'participant_ids': f"Foydalanuvchi topilmadi: {', '.join(str(item) for item in missing_ids)}"
            })

        is_group = validated_data.get('is_group', False)
        if not is_group:
            target_user = participants[0]
            existing_room = None
            candidate_rooms = (
                ChatRoom.objects.filter(
                    is_group=False,
                    can_add_participants=False,
                    mentorship__isnull=True,
                    barter_session__isnull=True,
                    participants=request.user,
                )
                .prefetch_related('participants')
                .order_by('-created_at')
            )
            for room in candidate_rooms:
                room_participant_ids = {participant.id for participant in room.participants.all()}
                if room_participant_ids == {request.user.id, target_user.id}:
                    existing_room = room
                    break
            if existing_room:
                return existing_room

            validated_data.setdefault('can_add_participants', False)
            validated_data['name'] = validated_data.get('name') or target_user.get_full_name() or target_user.email

        room = ChatRoom.objects.create(**validated_data)
        room.participants.add(request.user, *participants)
        return room

    @extend_schema_field(MessageSerializer)
    def get_last_message(self, obj):
        last_msg = obj.messages.last()
        if last_msg:
            return MessageSerializer(last_msg, context=self.context).data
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
    room_id = serializers.UUIDField(required=False)
    file = serializers.FileField()
    message_type = serializers.ChoiceField(choices=['IMAGE', 'FILE', 'AUDIO'], default='FILE')
