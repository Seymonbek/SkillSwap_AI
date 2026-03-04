from django.db import models
from django.conf import settings
from apps.common.models import BaseModel

class ChatRoom(BaseModel):
    """
    Ikki foydalanuvchi o'rtasidagi chat xonasi.
    Bu xona Mentorlik, Frilans yoki shunchaki suhbat uchun bo'lishi mumkin.
    """
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='chat_rooms')
    name = models.CharField(max_length=255, blank=True, null=True) # Masalan: "Python Darslari"

    def __str__(self):
        return f"Chat: {self.id}"

class Message(BaseModel):
    """
    Xabar.
    """
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField()
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.sender}: {self.content[:20]}"