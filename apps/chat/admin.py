from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import ChatRoom, Message
from .call_models import VideoCall


@admin.register(ChatRoom)
class ChatRoomAdmin(ModelAdmin):
    list_display = ('id', 'name', 'is_group', 'participant_count', 'can_add_participants', 'created_at')
    list_filter = ('is_group', 'can_add_participants', 'created_at')
    search_fields = ('name',)
    readonly_fields = ('id', 'created_at', 'updated_at')

    def participant_count(self, obj):
        return obj.participants.count()
    participant_count.short_description = "A'zolar soni"


@admin.register(Message)
class MessageAdmin(ModelAdmin):
    list_display = ('room', 'sender', 'message_type', 'short_content', 'is_read', 'read_at', 'created_at')
    list_filter = ('is_read', 'message_type', 'created_at')
    search_fields = ('sender__email', 'content')
    readonly_fields = ('room', 'sender', 'content', 'message_type', 'file', 'is_read', 'read_at', 'created_at')

    def short_content(self, obj):
        if obj.message_type != 'TEXT':
            return f"[{obj.get_message_type_display()}] {obj.content[:20]}"
        return obj.content[:30] + '...' if len(obj.content) > 30 else obj.content
    short_content.short_description = "Xabar matni"


@admin.register(VideoCall)
class VideoCallAdmin(ModelAdmin):
    list_display = ('caller', 'callee', 'call_type', 'status', 'duration_display', 'created_at')
    list_filter = ('call_type', 'status', 'created_at')
    search_fields = ('caller__email', 'callee__email')
    readonly_fields = (
        'caller', 'callee', 'room', 'call_type', 'status',
        'started_at', 'ended_at', 'duration_display',
        'caller_video_enabled', 'caller_audio_enabled',
        'callee_video_enabled', 'callee_audio_enabled',
    )