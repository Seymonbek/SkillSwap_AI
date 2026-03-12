from django.contrib import admin
from .models import ChatRoom, Message


@admin.register(ChatRoom)
class ChatRoomAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'participant_count', 'created_at')
    search_fields = ('name',)

    def participant_count(self, obj):
        return obj.participants.count()
    participant_count.short_description = "A'zolar soni"


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('room', 'sender', 'message_type', 'short_content', 'is_read', 'read_at', 'created_at')
    list_filter = ('is_read', 'message_type', 'created_at')
    search_fields = ('sender__email', 'content')
    readonly_fields = ('room', 'sender', 'content', 'message_type', 'file', 'is_read', 'read_at', 'created_at')

    def short_content(self, obj):
        if obj.message_type != 'TEXT':
            return f"[{obj.get_message_type_display()}] {obj.content[:20]}"
        return obj.content[:30] + '...' if len(obj.content) > 30 else obj.content
    short_content.short_description = "Xabar matni"