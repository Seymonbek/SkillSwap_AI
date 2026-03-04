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
        ('COMPLETED', 'Tugallangan'),
        ('IN_DISPUTE', 'Nizoli')
    )

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="contract")
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="client_contracts")
    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="freelancer_contracts")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)], verbose_name="Umumiy summa")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE', db_index=True)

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