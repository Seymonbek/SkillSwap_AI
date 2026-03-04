from django.db import models
from apps.common.models import BaseModel
from django.conf import settings

class PaymentTransaction(BaseModel):
    """
    Tizimdagi barcha pul harakatlari tarixi.
    Bu jadvalni hech qachon o'chirib bo'lmaydi
    """
    STATUS_CHOICES = (
        ('pending', 'Jarayonda'),
        ('success', 'Muvaffaqiyatli'),
        ('failed', 'Xatolik'),
        ('refunded', 'Qaytarilgan'),
    )

    TYPE_CHOICES = (
        ('deposit', 'Hisobni to\'ldirish'),  # User kartasidan pul kiritdi
        ('withdrawal', 'Pul yechish'),  # User kartasiga pul yechdi
        ('escrow_hold', 'Escrow muzlatish'),  # Ish boshlandi
        ('escrow_release', 'Escrow to\'lash'),  # Ish bitdi
        ('escrow_refund', 'Escrow qaytarish'), # Nizo bo'lganda
        ('subscription', 'Obuna sotib olish'),  # Premium
        ('buy_tokens', 'Token sotib olish'),  # Vaqt tokeni oldi
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='transactions')
    amount = models.DecimalField(max_digits=12, decimal_places=2)  # 10,000,000.00 gacha
    currency = models.CharField(max_length=3, default='USD')  # USD yoki UZS
    transaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')

    # Stripe yoki Payme'dan kelgan ID (Tekshirish uchun)
    provider_transaction_id = models.CharField(max_length=255, blank=True, null=True)
    payment_method = models.CharField(max_length=50, default='stripe')  # stripe, payme, click

    description = models.TextField(blank=True, null=True)  # "Python darsi uchun to'lov"

    related_contract = models.ForeignKey(
        'freelance.Contract',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transactions',
        verbose_name="Tegishli Shartnoma"
    )

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user} - {self.transaction_type} - {self.amount}$ ({self.status})"


class PayoutRequest(BaseModel):
    """
    🔥 YANGI: Pul yechish so'rovi (Withdrawal).
    Frilanser pulini kartasiga yoki bank hisobiga so'raydi.
    """
    STATUS_CHOICES = (
        ('PENDING', 'Kutilmoqda'),
        ('APPROVED', 'Tasdiqlandi (To\'lanmoqda)'),
        ('PAID', 'To\'landi'),
        ('REJECTED', 'Rad etildi'),
    )
    
    METHOD_CHOICES = (
        ('STRIPE', 'Stripe Connect (Xalqaro)'),
        ('BANK_TRANSFER', 'Bank hisob raqami (Wire)'),
        ('LOCAL_CARD', 'Uzcard/Humo (Mahalliy)'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payout_requests')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Summa ($)")
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='STRIPE')
    
    # Rekvizitlar (JSON formatda saqlaymiz, chunki har xil metodda har xil bo'ladi)
    details = models.JSONField(verbose_name="Rekvizitlar (Karta raqami, IBAN)")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    rejection_reason = models.TextField(blank=True, null=True, verbose_name="Rad etish sababi")

    def __str__(self):
        return f"Payout: {self.user.email} - ${self.amount} ({self.status})"