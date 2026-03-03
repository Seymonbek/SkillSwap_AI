from django.db import models
from django.conf import settings
from apps.common.models import BaseModel

class ChatRoom(BaseModel):
    # Xona nomi (ixtiyoriy, masalan: "Project Alpha Chat")
    name = models.CharField(max_length=255, blank=True, null=True)

    # Xonadagi odamlar
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="chat_rooms")

    # Agar bu chat aniq bir Shartnomaga tegishli bo'lsa
    contract = models.OneToOneField(
        'freelance.Contract',
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="chat_room"
    )

    def __str__(self):
        return f"Chat {self.name} ({self.participants.count()} members)"

class Message(BaseModel):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    content = models.TextField(verbose_name="Xabar matni")

    # Xabar o'qilganini bilish
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.sender.email}: {self.content[:20]}..."