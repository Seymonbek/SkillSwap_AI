from django.db import models
from django.conf import settings
from apps.common.models import BaseModel
from apps.common.validators import validate_file_type, validate_file_size


class ChatRoom(BaseModel):
    """
    Ikki foydalanuvchi o'rtasidagi chat xonasi.
    Bu xona Mentorlik, Frilans yoki shunchaki suhbat uchun bo'lishi mumkin.
    """
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='chat_rooms')
    name = models.CharField(max_length=255, blank=True, null=True)
    
    # 🔥 YANGI: Group chat va avatar
    is_group = models.BooleanField(default=False, verbose_name="Guruh chatimi?")
    avatar = models.ImageField(upload_to='chat/avatars/', null=True, blank=True, verbose_name="Xona rasmi")
    
    # Qo'shimcha sozlamalar
    can_add_participants = models.BooleanField(default=True, verbose_name="Ishtirokchilar qo'shish mumkinmi?")

    def __str__(self):
        return f"Chat: {self.id} {'(Guruh)' if self.is_group else ''}"

    def unread_count_for(self, user):
        """Aniq user uchun o'qilmagan xabarlar soni"""
        return self.messages.filter(is_read=False).exclude(sender=user).count()


class Message(BaseModel):
    """
    Xabar — matn, rasm, fayl yoki audio bo'lishi mumkin.
    """
    MESSAGE_TYPES = (
        ('TEXT', 'Matn'),
        ('IMAGE', 'Rasm'),
        ('FILE', 'Fayl'),
        ('AUDIO', 'Audio'),
    )

    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField(blank=True, default='')
    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES, default='TEXT')
    file = models.FileField(
        upload_to='chat/files/%Y/%m/', 
        null=True, blank=True, 
        validators=[validate_file_type, validate_file_size],
        verbose_name="Fayl (max 50MB)"
    )
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.sender}: {self.content[:20]}"