from django.db import models
from django.conf import settings
from apps.common.models import BaseModel


class Notification(BaseModel):
    TYPE_CHOICES = (
        ('success', '🟢 Muvaffaqiyatli'),
        ('info', '🔵 Ma\'lumot'),
        ('warning', '🟠 Ogohlantirish'),
        ('error', '🔴 Xatolik'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)  # Masalan: "To'lov qabul qilindi"
    message = models.TextField()  # Masalan: "Sizning hisobingizdan 10$ yechildi."
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='info')

    is_read = models.BooleanField(default=False)  # O'qildimi?

    # Qo'shimcha: Xabarni bosganda qayerga borish kerak?
    link = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user} - {self.title}"