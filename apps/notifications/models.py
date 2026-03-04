from django.db import models
from apps.common.models import BaseModel
from django.conf import settings

class Notification(BaseModel):
    """
    Foydalanuvchiga yuborilgan barcha xabarnomalar tarixi.
    """
    TYPE_CHOICES = (
        ('SYSTEM', 'Tizim xabari'),
        ('PAYMENT', 'To\'lov va Moliya'),
        ('DISPUTE', 'Nizo va Moderatsiya'),
        ('CHAT', 'Yangi xabar'),
        ('BARTER', 'Barter taklifi'),
        ('FREELANCE', 'Ish taklifi'),
    )

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='SYSTEM')
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.recipient} - {self.title}"