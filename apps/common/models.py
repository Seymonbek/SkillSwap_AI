from django.db import models
import uuid
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator

class SoftDeleteManager(models.Manager):
    """
    Bu manager '.objects.all()' chaqirilganda faqat 'is_delete=False' bo'lgan
    obyektlarni qaytarishni ta'minlaydi.
    """
    def get_queryset(self):
        return super().get_queryset().filter(is_delete=False)


class BaseModel(models.Model):
    """
        Barcha modellar uchun asosiy Ota-Model (Base Model).
        Har bir jadvalda avtomatik ID (UUID) va vaqt bo'lishini ta'minlaydi.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, unique=True)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan vaqt")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Yanilangan vaqt")
    is_delete = models.BooleanField(default=False, verbose_name="O'chirilganmi")
    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True
        ordering = ['-created_at']


class AuditLog(models.Model):
    """
    Tizimdagi barcha muhim o'zgarishlar tarixi.
    """
    ACTION_CHOICES = (
        ('CREATE', 'Yaratish'),
        ('UPDATE', 'O\'zgartirish'),
        ('DELETE', 'O\'chirish'),
        ('LOGIN', 'Kirish'),
        ('LOGOUT', 'Chiqish'),
        ('SENSITIVE', 'Muhim amal'),
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='audit_logs')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    target_model = models.CharField(max_length=100, blank=True, null=True)
    target_id = models.CharField(max_length=100, blank=True, null=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.actor} - {self.action} - {self.target_model}"


class PlatformSettings(models.Model):
    """
    🔥 YANGI: Admin boshqaradigan sozlamalar.
    Bu yerda faqat bitta yozuv bo'ladi (Singleton model).
    """
    freelance_commission_default = models.DecimalField(max_digits=5, decimal_places=2, default=10.00, verbose_name="Freelance Komissiyasi (Oddiy user, %)")
    freelance_commission_pro = models.DecimalField(max_digits=5, decimal_places=2, default=5.00, verbose_name="Freelance Komissiyasi (PRO user, %)")
    barter_commission = models.DecimalField(max_digits=5, decimal_places=2, default=1.00, verbose_name="Barter Komissiyasi (Token)")
    
    # Boshqa sozlamalar
    premium_job_cost = models.IntegerField(default=50, verbose_name="Premium E'lon narxi (Token)")
    max_submission_file_mb = models.PositiveIntegerField(default=50, verbose_name="Maks fayl hajmi (MB)")

    # 🧊 Token Freeze sozlamalari
    token_reactivation_fee = models.PositiveIntegerField(default=5, verbose_name="Token reaktivatsiya jarimasi (Token)")

    # 💾 Media Lifecycle sozlamalari (Storage Bankruptcy himoyasi)
    max_dispute_evidence_mb = models.PositiveIntegerField(default=20, verbose_name="Maks nizo dalil hajmi (MB)")
    media_retention_days = models.PositiveIntegerField(default=90, verbose_name="Eski media saqlash muddati (kun)")

    def save(self, *args, **kwargs):
        # Faqat bitta yozuv bo'lishini ta'minlaymiz
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        # Sozlamalarni oson olish uchun
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Platforma Sozlamalari"

    class Meta:
        verbose_name_plural = "Platforma Sozlamalari"