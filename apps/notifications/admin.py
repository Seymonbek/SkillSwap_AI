from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(ModelAdmin):
    list_display = ('recipient', 'title', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('recipient__email', 'title', 'message')

    # Admin xabarni o'zgartira olmasin, faqat ko'rsin (Logika buzilmasligi uchun)
    readonly_fields = ('recipient', 'title', 'message', 'notification_type', 'created_at')

    def has_add_permission(self, request):
        return False  # Admindan qo'lda xabar yaratilmaydi, faqat tizim yaratadi