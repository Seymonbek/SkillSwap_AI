from rest_framework import serializers
from djoser.serializers import UserSerializer as BaseUserCreateSerializer, UserCreateSerializer
from .models import User, Review, SkillTest, PortfolioProject, KYC
from rest_framework.exceptions import ValidationError

class UserCreateSerializer(BaseUserCreateSerializer):
    """
    Foydalanuvchi yaratish (ro'yxatdan o'tish) uchun serializer
    """
    class Meta(UserCreateSerializer.Meta):
        # Model sifatida o'zimizning User modelimizni ko'rsatamiz
        model = User

        # Ro'yxatdan o'tishda so'raladigan maydonlar
        fields = ('id', 'email', 'first_name', 'last_name', 'password')


class SkillTestSerializer(serializers.ModelSerializer):
    class Meta:
        model = SkillTest
        fields = ['id', 'skill_name', 'score', 'passed', 'certificate_url', 'created_at']
        read_only_fields = ['score', 'passed', 'certificate_url', 'created_at'] # Bularni faqat AI to'ldiradi


class PortfolioProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioProject
        fields = ['id', 'title', 'description', 'project_url', 'is_verified', 'ai_score', 'ai_feedback', 'created_at']
        read_only_fields = ['is_verified', 'ai_score', 'ai_feedback', 'created_at'] # Bularni faqat AI to'ldiradi


class UserSerializer(serializers.ModelSerializer):
    """Foydakanuvchi malumotlarini ko'rsatish uchun serializer"""
    skill_tests = SkillTestSerializer(many=True, read_only=True)
    portfolio_projects = PortfolioProjectSerializer(many=True, read_only=True)

    class Meta:
        model = User
        # API orqali qaysi malumotlarni ko'rsatish kerakligi
        fields = (
            'id', 'email', 'first_name', 'last_name', 'avatar', 'bio',
            'barter_rating', 'freelance_rating',
            'streak_days', 'last_activity',
            'is_kyc_verified', 'is_two_factor_enabled',
            'skill_tests', 'portfolio_projects' # 🔥 YANGI: Profil ichida ko'rinadi
        )
        # Faqat o'qish uchun mo'ljallangan maydonlar (User o'zi o'zgartira olmasin!)
        read_only_fields = (
            'email', 'barter_rating', 'freelance_rating',
            'streak_days', 'last_activity',
            'is_kyc_verified', 'is_two_factor_enabled'
        )


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ['id', 'reviewer', 'receiver', 'review_type', 'rating', 'comment', 'session', 'contract', 'created_at']
        read_only_fields = ['reviewer', 'created_at']

    def validate(self, data):
        # O'ziga o'zi baho bera olmaydi
        if data['receiver'] == self.context['request'].user:
            raise ValidationError("O'zingizga baho bera olmaysiz.")

        # Yoki Sessiya, yoki Shartnoma bo'lishi shart
        if not data.get('session') and not data.get('contract'):
            raise ValidationError("Baho qaysi dars yoki shartnoma uchunligini ko'rsating.")

        return data

class TwoFactorSetupSerializer(serializers.Serializer):
    """
    2FA ni yoqish uchun QR kod so'rash.
    """
    pass

class TwoFactorVerifySerializer(serializers.Serializer):
    """
    2FA kodini tasdiqlash.
    """
    code = serializers.CharField(max_length=6, min_length=6)


class KYCSerializer(serializers.ModelSerializer):
    """KYC holati va ma'lumotlarini ko'rsatish"""
    class Meta:
        model = KYC
        fields = ['id', 'document_photo', 'selfie_photo', 'status', 'rejection_reason', 'created_at']
        read_only_fields = ['status', 'rejection_reason', 'created_at']


class KYCSubmitSerializer(serializers.Serializer):
    """KYC hujjat va selfie yuklash uchun"""
    document_photo = serializers.ImageField(help_text="Pasport, ID karta yoki haydovchilik guvohnomasi rasmi")
    selfie_photo = serializers.ImageField(help_text="Hujjat bilan birga tushgan selfie rasm")