from django.db import models
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from apps.common.models import BaseModel

class SubscriptionPlan(BaseModel):
    """
    Tariflar rejasi
    """
    DURATION_CHOICES = (
        ('monthly', '1 Oy'),
        ('yearly', '1 Yil'),
    )

    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    price = models.DecimalField(max_digits=6, decimal_places=2)
    description = models.TextField(blank=True)
    duration = models.CharField(max_length=20, choices=DURATION_CHOICES, default='monthly')

    # Bu tarifda nimalar bor?
    features = models.JSONField(default=list)

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} - ${self.price}"

class UserSubscription(BaseModel):
    """
    Foydalanuvchining obunasi tarixi
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='subscriptions')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT)

    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField()

    is_active = models.BooleanField(default=True)
    auto_renew = models.BooleanField(default=False) # Keyinchalik avto-yechish uchun

    def save(self, *args, **kwargs):
        # Agar yangi obuna bo'lsa tugash vaqtini hizoblaymiz
        if not self.end_date:
            days = 30 if self.plan.duration == 'monthly' else 365
            self.end_date = timezone.now() + timedelta(days=days)
        super().save(*args, **kwargs)

    @property
    def is_valid(self) -> bool:
        """Hozir obuna kuchidami"""
        return self.is_active and self.end_date > timezone.now()

    def __str__(self):
        return f"{self.user} -> {self.plan} ({self.end_date.date()} gacha)"