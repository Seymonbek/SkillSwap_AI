from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.contrib.auth.models import AbstractUser
from apps.common.models import BaseModel
from apps.users.managers import CustomUserManager


AbstractUser._meta.get_field('username')._unique = False
AbstractUser._meta.get_field('username').blank = True
AbstractUser._meta.get_field('username').null = True

class User(AbstractUser):
    """
    SkillSwap AI uchun maxsus foydalanuvchi modeli.
    """

    username = None

    # Email orqali ro'yxatdan o'tishni majburiy va unikal qilamiz
    email = models.EmailField(unique=True, verbose_name="Email pochta")

    # Tizim logion sifatida email ni qabul qiladi
    USERNAME_FIELD = "email"

    # username majburiy emasligini bildiramiz (email yetarli)
    REQUIRED_FIELDS = []

    # Yuqorida yozgan CustomUserManager ni ulab qo'yamiz
    objects = CustomUserManager()

    # Avater va Bio (Iqtisodiy portret)
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True, verbose_name="Profil rasmi")
    bio = models.TextField(null=True, blank=True, help_text="Foydalanuvchi o'zi, tajribasi va nima qila olishi haqida")

    # Reputatsiya (Ikkala olam uchun)
    barter_rating = models.FloatField(default=0.0, validators=[MinValueValidator(0.0), MaxValueValidator(5.0)], verbose_name="Barter ratingi")
    freelance_rating = models.FloatField(default=0.0, validators=[MinValueValidator(0.0), MaxValueValidator(5.0)], verbose_name="Freelace ratingi")

    # Gemification & Streaks (olov)
    streak_days = models.IntegerField(default=0, verbose_name="Ketma-ket kirish kunlari")

    # Xavfsizlik
    is_kyc_verified = models.BooleanField(default=False, verbose_name="Shaxsi tasdiqlanganmi?")

    last_activity = models.DateTimeField(null=True, blank=True)  # Oxirgi marta qachon harakat qildi?

    def __str__(self):
        # Qulaylik uchun ism-familiya bo'lsa shuni, bo'lmasa emailni qaytaradi
        full_name = self.get_full_name()
        return f"{full_name} ({self.email})" if full_name else self.email


class Wallet(BaseModel):
    """
    SkillSwap AI ning iqtisodiy yuragi. Foydalanuvchining hamyoni.
    Bu yerda pul va tokenlar saqlanadi.
    MOLIYAVIY XAVFSIZLIK: Bu yerda qat'iy ravishda DecimalField ishlatiladi!
    """

    # User orqali hamyonga oson murojat qilish uchun bir odamga bir hamyon
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="wallet", verbose_name="Egasi")

    # Vaqt tokeni max_digits=10 (jami 10 xonali son), decimal_places=2 (verguldan keyin 2 xona, masalan: 10.50 token)
    time_tokens = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Vaqt tokenlari (⏳)")

    # Valyuta
    usd_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0.00)],  verbose_name="Haqiqiy pul balansi ($)")

    # ESCROW MUZLATILGAN PULLAR
    # Mijoz pulni to'laganda avval shu yerga tushadi va ish bitguncha "muzlab" turadi.
    frozen_usd = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0.00)], verbose_name="Muzlatilgan pullar (Escroe)")


    def __str__(self):
        return f"Hamyon: {self.user.email} | ⏳ {self.time_tokens} | 💵 ${self.usd_balance}"


# apps/users/models.py ichiga qo'shing

class KYC(BaseModel):
    """
    Foydalanuvchi shaxsini tasdiqlash modeli (Know Your Customer).
    Bu ishonchli ekotizim yaratish uchun kerak.
    """
    STATUS_CHOICES = (
        ('PENDING', 'Kutilmoqda'),
        ('APPROVED', 'Tasdiqlandi'),
        ('REJECTED', 'Rad etildi'),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="kyc_data", verbose_name="Foydalanuvchi")

    # Hujjat turi (Pasport yoki ID)
    document_photo = models.ImageField(upload_to='kyc/documents/', verbose_name="Hujjat rasmi")

    # Selfie (Hujjat bilan tushgan rasm)
    selfie_photo = models.ImageField(upload_to='kyc/selfies/', verbose_name="Selfie rasm")

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING', verbose_name="Holati")

    # Agar rad etilsa sababi
    rejection_reason = models.TextField(null=True, blank=True, verbose_name="Rad etilish sababi")

    class Meta:
        verbose_name = "Shaxs tasdiqlovi"
        verbose_name_plural = "Shaxs tasdiqlovlari"

    def __str__(self):
        return f"{self.user.email} - {self.status}"


class Review(BaseModel):
    """
    Foydalanuvchilarning bir-biriga bergan baholari
    """
    REVIEW_TYPES = (
        ('BARTER', 'Barter'),
        ('FREELANCE', 'Freelance'),
    )

    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="given_reviews", verbose_name="Baho beruvchi")
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_reviews", verbose_name="Baho oluvchi")

    review_type = models.CharField(max_length=20, choices=REVIEW_TYPES, verbose_name="Baho turi")

    # 1 dan 5 gacha yulduzcha
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)], verbose_name="Yulduzcha (1-5)")
    comment = models.TextField(verbose_name="Izoh")

    # Qaysi dars yoki loyiha uchun yozilgani (Ikkalasidan biri bo'lishi shart)
    session = models.ForeignKey('barter.BarterSession', on_delete=models.SET_NULL, null=True, blank=True, related_name='reviews')
    contract = models.ForeignKey('freelance.Contract', on_delete=models.SET_NULL, null=True, blank=True, related_name='reviews')

    class Meta:
        ordering = ['-created_at']
        # Bitta odam bitta darsga faqat 1 marta baho bera olsin
        constraints = [
            models.UniqueConstraint(fields=['reviewer', 'session'], name='unique_session_review'),
            models.UniqueConstraint(fields=['reviewer', 'contract'], name='unique_contract_review'),
        ]

    def __str__(self):
        return f"{self.reviewer} -> {self.receiver} ({self.rating} ⭐️)"