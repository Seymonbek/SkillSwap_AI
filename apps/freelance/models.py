from django.db import models
from django.conf import settings
from apps.common.models import BaseModel
from django.core.validators import MinValueValidator

# 1. Ish eloni (Mijoz yaratadi)
class Job(BaseModel):
    STATUS_CHOICES = (
        ('DRAFT', 'Qoralama (AI yaratdi)'),  # 🔥 YANGI: AI endi yaratganda shu xolatda bo'ladi
        ('OPEN', 'Ochiq (Frilanser qidirilmoqda)'),
        ('IN_PROGRESS', 'Jarayonda'),
        ('COMPLETED', 'Tugallangan'),
        ('CANCELLED', 'Bekor qilingan'),
    )
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="client_jobs")
    title = models.CharField(max_length=255, verbose_name="Loyiha nomi")
    description = models.TextField(verbose_name="Loyiha haqida to'liq ma'lumot (TZ)")

    required_skills = models.JSONField(default=list, blank=True, verbose_name="Kerakli ko'nikmalar")
    suggested_milestones = models.JSONField(default=list, blank=True, verbose_name="AI tavsiya qilgan bosqichlar")

    # 🔥 YANGI: Indekslash (Tezkor qidiruv uchun)
    budget = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)], null=True, blank=True, verbose_name="Budget ($)", db_index=True)
    deadline = models.DateField(null=True, blank=True ,verbose_name="Topshiriq muddati", db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', db_index=True)
    
    # 🔥 YANGI: Tokenomics (Token yutish)
    is_premium = models.BooleanField(default=False, verbose_name="Premium E'lon (Token evaziga)")

    def __str__(self):
        return f"Ish: {self.title} | Mijoz: {self.client.email}"


# 2. FRILANSER TAKLIFI
class Proposal(BaseModel):
    STATUS_CHOICES = (
        ('PENDING', 'Kutilmoqda'),
        ('ACCEPTED', 'Qabul qilindi'),
        ('REJECTED', 'Rad etildi'),
    )

    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="proposals")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="proposals")
    cover_letter = models.TextField(verbose_name="Nega aynan men? (Xat)")
    proposed_price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)], verbose_name="So'ralyotgan narx ($)")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', db_index=True)

    def __str__(self):
        return f"Taklif: {self.freelancer.email} -> {self.job.title}"


# 3. SARTNOMA (Taklif qabul qilinganda avtomatik ochiladi)
class Contract(BaseModel):
    STATUS_CHOICES = (
        ('ACTIVE', 'Faol'),
        ('PENDING_APPROVAL', 'Tasdiq kutilmoqda'),
        ('COMPLETED', 'Tugallangan'),
        ('IN_DISPUTE', 'Nizoli')
    )

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="contract")
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="client_contracts")
    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="freelancer_contracts")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)], verbose_name="Umumiy summa")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE', db_index=True)

    # ⚖️ AI DISCLAIMER (Human-in-the-Loop)
    # AI shartnoma tuzganda, ikkala tomon ham "O'qib chiqdim" deb tasdiqlashi SHART.
    # Bu bizni yuridik javobgarlikdan 100% himoya qiladi.
    ai_disclaimer_client = models.BooleanField(
        default=False,
        verbose_name="Mijoz AI shartnomani tasdiqladi",
        help_text="'Men AI yozgan shartnomani o'qib chiqdim va mas'uliyatni zimmamga olaman'"
    )
    ai_disclaimer_freelancer = models.BooleanField(
        default=False,
        verbose_name="Frilanser AI shartnomani tasdiqladi",
        help_text="'Men AI yozgan shartnomani o'qib chiqdim va mas'uliyatni zimmamga olaman'"
    )

    def __str__(self):
        return f"Shartnoma: {self.client.email} & {self.freelancer.email}"


# 4. Bosqichlar - pul bosqichma-bosqich to'lanadi
class Milestone(BaseModel):
    STATUS_CHOICES = (
        ('PENDING', 'Kutilmoqda (Pul to\'lanmagan)'),
        ('FUNDED', 'Muzlatildi (Escrow - Ish boshlash mumkin)'),
        ('COMPLETED', 'To\'landi (Freelancerga tushdi)'),
    )

    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name="milestones")
    title = models.CharField(max_length=255, verbose_name="Bosqich nomi (masalan: Dizayn qismi)")
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)], verbose_name="Bosqich summasi")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    due_date = models.DateField(verbose_name="Bosqich muddati")

    def __str__(self):
        return f"Bosqich: {self.title} - ${self.amount} ({self.status})"


# 5. ISHNI TOPSHIRISH (DELIVERY / SUBMISSION)
class WorkSubmission(BaseModel):
    """
    📦 Frilanser ishni tugatgach, natijani (fayl, link, izoh) shu yerga topshiradi.
    Mijoz ko'rib chiqib: Qabul / Qayta ishlash / Nizo ochish mumkin.
    """
    STATUS_CHOICES = (
        ('SUBMITTED', 'Topshirildi (Mijoz ko\'rib chiqmoqda)'),
        ('APPROVED', 'Qabul qilindi (Pul to\'landi)'),
        ('REVISION_REQUESTED', 'Qayta ishlash so\'raldi'),
        ('DISPUTED', 'Nizoli (Adminlar ko\'rmoqda)'),
    )

    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name='submissions')
    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='work_submissions')

    # Natija fayli (ZIP, PDF, Rasm, va h.k.)
    file = models.FileField(
        upload_to='submissions/%Y/%m/',
        null=True, blank=True,
        verbose_name="Topshiriq fayli"
    )
    # Tashqi link (Figma, GitHub, Google Drive)
    link = models.URLField(
        max_length=500,
        blank=True,
        verbose_name="Tashqi havola (Figma, GitHub, Drive)"
    )
    # Frilanser izohi
    comment = models.TextField(
        verbose_name="Frilanser izohi",
        help_text="Masalan: 'Mana aka, ishingiz tayyor, tekshirib oling'"
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='SUBMITTED', db_index=True)
    revision_number = models.PositiveIntegerField(default=1, verbose_name="Nechahchi topshirish")

    # Mijoz izohi (qayta ishlash so'raganda)
    client_feedback = models.TextField(
        blank=True,
        verbose_name="Mijoz izohi",
        help_text="Masalan: 'Logotipning rangini o'zgartiring'"
    )

    def clean(self):
        """Fayl hajmini PlatformSettings dan tekshirish."""
        from apps.common.models import PlatformSettings
        from django.core.exceptions import ValidationError

        if self.file:
            settings_obj = PlatformSettings.load()
            max_bytes = settings_obj.max_submission_file_mb * 1024 * 1024
            if self.file.size > max_bytes:
                raise ValidationError(
                    f"Fayl hajmi {settings_obj.max_submission_file_mb} MB dan oshmasligi kerak. "
                    f"Sizning faylingiz: {round(self.file.size / 1024 / 1024, 1)} MB"
                )

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Topshiriq (Submission)"
        verbose_name_plural = "Topshiriqlar"

    def __str__(self):
        return f"Topshiriq #{self.revision_number}: {self.contract} | {self.status}"