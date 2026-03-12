from django.db import models
from django.conf import settings
from apps.common.models import BaseModel


class VideoCall(BaseModel):
    """
    Video/Audio qo'ng'iroq tarixi.
    Har bir qo'ng'iroq haqidagi ma'lumotlar shu yerda saqlanadi.
    """
    CALL_TYPES = (
        ('VIDEO', 'Video qo\'ng\'iroq'),
        ('AUDIO', 'Ovozli qo\'ng\'iroq'),
        ('SCREEN_SHARE', 'Ekran ulashish'),
    )

    STATUS_CHOICES = (
        ('RINGING', 'Jiringlamoqda'),
        ('ACTIVE', 'Faol'),
        ('ENDED', 'Tugadi'),
        ('MISSED', 'Javobsiz'),
        ('REJECTED', 'Rad etildi'),
    )

    # Qo'ng'iroq ishtirokchilari
    caller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='outgoing_calls', verbose_name="Qo'ng'iroq qiluvchi"
    )
    callee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='incoming_calls', verbose_name="Qabul qiluvchi"
    )

    # Qaysi chat xonasida
    room = models.ForeignKey(
        'chat.ChatRoom', on_delete=models.CASCADE,
        related_name='video_calls', verbose_name="Chat xonasi"
    )

    # Qo'ng'iroq turi va holati
    call_type = models.CharField(max_length=15, choices=CALL_TYPES, default='VIDEO')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='RINGING', db_index=True)

    # Vaqtlar
    started_at = models.DateTimeField(null=True, blank=True, verbose_name="Boshlangan vaqt")
    ended_at = models.DateTimeField(null=True, blank=True, verbose_name="Tugagan vaqt")

    # Media holatlari (kamera/mikrofon)
    caller_video_enabled = models.BooleanField(default=True)
    caller_audio_enabled = models.BooleanField(default=True)
    callee_video_enabled = models.BooleanField(default=True)
    callee_audio_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Video qo'ng'iroq"
        verbose_name_plural = "Video qo'ng'iroqlar"

    def __str__(self):
        return f"{self.caller} → {self.callee} ({self.get_call_type_display()}) [{self.status}]"

    @property
    def duration_seconds(self):
        """Qo'ng'iroq davomiyligi (sekundlarda)"""
        if self.started_at and self.ended_at:
            return int((self.ended_at - self.started_at).total_seconds())
        return 0

    @property
    def duration_display(self):
        """Inson o'qiy oladigan davomiylik (05:32)"""
        total = self.duration_seconds
        minutes = total // 60
        seconds = total % 60
        return f"{minutes:02d}:{seconds:02d}"
