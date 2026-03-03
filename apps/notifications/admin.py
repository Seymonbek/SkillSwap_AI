from django.contrib import admin
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('user__email', 'title', 'message')

    # Admin xabarni o'zgartira olmasin, faqat ko'rsin (Logika buzilmasligi uchun)
    readonly_fields = ('user', 'title', 'message', 'notification_type', 'link', 'created_at')

    def has_add_permission(self, request):
        return False  # Admindan qo'lda xabar yaratilmaydi, faqat tizim yaratadi