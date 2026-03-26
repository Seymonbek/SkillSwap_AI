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
    action_url = models.CharField(max_length=500, blank=True, null=True)
    entity_type = models.CharField(max_length=50, blank=True, null=True)
    entity_id = models.CharField(max_length=100, blank=True, null=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.recipient} - {self.title}"
