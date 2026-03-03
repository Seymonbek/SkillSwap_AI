from django.db import models
from django.conf import settings
from apps.common.models import BaseModel

class Category(BaseModel):
    name = models.CharField(max_length=100, unique=True, verbose_name="Kategoriya nomi")
    icon = models.ImageField(upload_to="categories/", null=True, blank=True, verbose_name="Ikonka")

    class Meta:
        verbose_name = "Kategoriya"
        verbose_name_plural = "Kategoriyalar"

    def __str__(self):
        return self.name


class Skill(BaseModel):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="skills", verbose_name="Kategoriyasi")
    name = models.CharField(max_length=100, unique=True, verbose_name="Ko\'nikma nomi")

    class Meta:
        verbose_name = "Ko\'nikma"
        verbose_name_plural = "Ko\'nikmalar"

    def __str__(self):
        return f"{self.category.name} | {self.name}"


class UserSkill(BaseModel):
    # Foydalanuvchi bu bilimni o'rgatadimi yoki o'zi o'rganmoqchimi?
    TYPE_CHOICES = (
        ('TEACH', 'O\'rgataman (Mentor)'),
        ('LEARN', 'O\'rganaman (Talaba)'),
    )

    LEVEL_CHOICES = (
        ('BEGINNER', 'Boshlang\'ich'),
        ('INTERMEDIATE', 'O\'rta'),
        ('EXPERT', 'Ekspert'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_skills")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, verbose_name="Ko'nikma")
    skill_type = models.CharField(max_length=10, choices=TYPE_CHOICES, verbose_name="Rol")
    experience_level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default='BEGINNER', verbose_name="Daraja")

    class Meta:
        # Bitta odam bitta fanni ham TEACH ham LEARN qilib bitta vaqtda belgilay olmaydi
        constraints = [models.UniqueConstraint(
            fields=['user', 'skill', 'skill_type'],
            condition=models.Q(is_delete=False),
            name="unique_active_user_skill"
        )]

    def __str__(self):
        return f"{self.user.email} - {self.skill.name} ({self.skill_type})"


class BarterSession(BaseModel):
    """Vaqtni tokenga aylantiruvchi dars xonasi"""
    STATUS_CHOICES = (
        ('SCHEDULED', 'Rejalashtirilgan'),
        ('IN_PROGRESS', 'Dars ketyapti'),
        ('COMPLETED', 'Yakunlangan'),
        ('CANCELLED', 'Bekor qilingan'),
    )

    mentor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mentor_session", verbose_name="O'rgatuvchi")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attended_session", verbose_name="O'rganuvchi")
    skill = models.ForeignKey(Skill, on_delete=models.SET_NULL, null=True, verbose_name="Qaysi fan bo'yicha?")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='SCHEDULED')

    # Taymer uchun vaqtlar
    started_at = models.DateTimeField(null=True, blank=True, verbose_name="Boshlangan vaqti")
    ended_at = models.DateTimeField(null=True, blank=True, verbose_name="Tugagan vaqti")

    # Qancha vaqt ketdi va qancha token ishladi
    duration_minutes = models.PositiveIntegerField(default=0, verbose_name="Davomiyligi (daqiqa)")
    earned_tokens = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Ishlangan tokenlar")
    video_room_url = models.URLField(max_length=500, blank=True, null=True, verbose_name="Video Chat Linki")

    class Meta:
        verbose_name = "Barter Sessiyasi"
        verbose_name_plural = "Barter Sessiyalari"

    def __str__(self):
        return f"{self.skill.name}: {self.mentor.email} -> {self.student.email} ({self.status})"
