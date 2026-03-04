from django.db import models
from django.conf import settings
from apps.common.models import BaseModel
from django.core.validators import MinValueValidator


class Dispute(BaseModel):
    """
    NIZOLAR MARKAZI (THE COURT)
    Mijoz va Frilanser kelisha olmasa, shu yerda 'Delo' ochiladi.
    """

    # 1. Nizo holati
    STATUS_CHOICES = (
        ('OPEN', 'Ochiq (Admin ko\'rib chiqmoqda)'),
        ('UNDER_REVIEW', 'Dalillar o\'rganilmoqda'),
        ('RESOLVED', 'Hal qilindi (Yopilgan)'),
        ('CANCELLED', 'Bekor qilindi (Tomonlar o\'zaro kelishdi)'),
    )

    # 2. Hakamning hukmi (Qaror turlari)
    RESOLUTION_CHOICES = (
        ('REFUND_CLIENT', 'Mijozga 100% qaytarish (Ish bajarilmadi)'),
        ('RELEASE_FREELANCER', 'Frilanserga 100% berish (Ish to\'liq)'),
        ('SPLIT', 'Bo\'lib berish (Ish qisman bajarildi)'),
    )

    # Qaysi shartnoma ustida urush ketyapti?
    # OneToOneField EMAS, ForeignKey bo'lishi kerak, chunki null bo'lishi mumkin (Barter uchun)
    contract = models.ForeignKey(
        'freelance.Contract',
        on_delete=models.CASCADE,
        related_name='disputes',
        verbose_name="Shartnoma (Freelance)",
        null=True, blank=True
    )

    # 🔥 YANGI: Barter darsi bo'yicha nizo
    session = models.ForeignKey(
        'barter.BarterSession',
        on_delete=models.CASCADE,
        related_name='disputes',
        verbose_name="Dars (Barter)",
        null=True, blank=True
    )

    # Kim nizo ochdi? (Mijoz yoki Frilanser)
    initiator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='initiated_disputes',
        verbose_name="Da'vogar"
    )

    # Da'vo sababi
    reason = models.TextField(verbose_name="Nizo sababi (Da'vo matni)")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN')

    # --- ADMIN HUKMI (JUDGEMENT) ---
    resolution = models.CharField(max_length=20, choices=RESOLUTION_CHOICES, null=True, blank=True)
    admin_comment = models.TextField(blank=True, verbose_name="Hakam xulosasi")
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name="Hal qilingan vaqt")

    # --- MOLIYAVIY YECHIM (SPLIT bo'lganda kerak) ---
    # Masalan: Contract $100. Admin: "Mijozga $30, Frilanserga $70".
    refund_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0.00)],
        verbose_name="Mijozga qaytadigan summa"
    )
    release_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(0.00)],
        verbose_name="Frilanserga beriladigan summa"
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Nizo (Dispute)"
        verbose_name_plural = "Nizolar"

    def __str__(self):
        target = self.contract if self.contract else self.session
        return f"Nizo: {target} | Status: {self.status}"


class DisputeEvidence(BaseModel):
    """
    DALILLAR (EVIDENCE)
    Skrinshotlar, PDF, Yozishmalar tarixi.
    Admin bularni ko'rib qaror qabul qiladi.
    """
    dispute = models.ForeignKey(Dispute, on_delete=models.CASCADE, related_name='evidences')
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Yuklovchi")

    # Fayllarni yillar va oylar bo'yicha papkalarga taxlaymiz (Server tartibli bo'lishi uchun)
    file = models.FileField(upload_to='disputes/evidence/%Y/%m/', verbose_name="Dalil fayl")

    description = models.CharField(max_length=255, blank=True, verbose_name="Izoh")

    class Meta:
        ordering = ['created_at']
        verbose_name = "Dalil"
        verbose_name_plural = "Dalillar"

    def __str__(self):
        return f"Dalil: {self.uploader.email} ({self.file.name})"