from django.db import models
from django.conf import settings
from apps.common.models import BaseModel
from django.core.validators import MinValueValidator

class BarterSession(BaseModel):
    """
    Bir martalik dars sessiyasi.
    """
    STATUS_CHOICES = (
        ('PENDING', 'Kutilmoqda'),
        ('SCHEDULED', 'Rejalashtirilgan'),
        ('CONFIRMED', 'Tasdiqlandi'),
        ('IN_PROGRESS', 'Jarayonda (Dars boshlanganlar)'),
        ('COMPLETED', 'Tugallandi'),
        ('CANCELLED', 'Bekor qilindi'),
    )

    mentor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mentor_sessions')
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='student_sessions')

    topic = models.CharField(max_length=255, verbose_name="Dars mavzusi")
    scheduled_time = models.DateTimeField(verbose_name="Dars vaqti")
    duration_minutes = models.IntegerField(default=60, verbose_name="Davomiyligi (daqiqa)")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')

    # Tokenlar dars tugagach hisoblanadi
    token_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Dars narxi (Token)")

    # 🔥 Live Time Tracking (services.py da ishlatiladi)
    started_at = models.DateTimeField(null=True, blank=True, verbose_name="Dars boshlangan vaqt")
    ended_at = models.DateTimeField(null=True, blank=True, verbose_name="Dars tugagan vaqt")
    earned_tokens = models.IntegerField(default=0, verbose_name="Ishlangan tokenlar")
    chat_room = models.OneToOneField(
        'chat.ChatRoom',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='barter_session',
        verbose_name="Sessiya chat xonasi",
    )

    def __str__(self):
        return f"{self.mentor} -> {self.student}: {self.topic}"


class MentorshipRequest(BaseModel):
    """
    🔥 YANGI: Uzoq muddatli mentorlik so'rovi.
    Bu yerda o'quvchi va ustoz kelishib oladi.
    """
    STATUS_CHOICES = (
        ('PENDING', 'Taklif yuborildi'),
        ('NEGOTIATING', 'Vaqt kelishilmoqda'), # Chat faol bo'ladi
        ('ACCEPTED', 'Qabul qilindi (Obuna faol)'),
        ('REJECTED', 'Rad etildi'),
        ('CANCELLED', 'Bekor qilindi'),
        ('COMPLETED', 'Obuna tugadi'),
    )

    mentor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mentorship_offers')
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mentorship_requests')

    message = models.TextField(verbose_name="Xabar (Maqsad)")

    # Kelishilgan vaqtlar (JSON formatda: ["Mon 10:00", "Wed 14:00"])
    proposed_schedule = models.JSONField(default=list, blank=True, verbose_name="Taklif qilingan vaqtlar")

    duration_months = models.IntegerField(default=1, verbose_name="Davomiyligi (Oy)")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')

    # Chat xonasi bilan bog'lash (OneToOne)
    chat_room = models.OneToOneField('chat.ChatRoom', on_delete=models.SET_NULL, null=True, blank=True, related_name='mentorship')

    def __str__(self):
        return f"Mentorlik: {self.student} -> {self.mentor} ({self.status})"
