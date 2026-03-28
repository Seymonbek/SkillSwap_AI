from rest_framework import serializers
from djoser.serializers import UserSerializer as DjoserUserSerializer, UserCreateSerializer as DjoserUserCreateSerializer
from drf_spectacular.utils import extend_schema_field
from .models import User, Review, SkillTest, PortfolioProject, KYC
from rest_framework.exceptions import ValidationError

class UserCreateSerializer(DjoserUserCreateSerializer):
    """
    Foydalanuvchi yaratish (ro'yxatdan o'tish) uchun serializer
    """
    class Meta(DjoserUserCreateSerializer.Meta):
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


class UserLiteSerializer(serializers.ModelSerializer):
    """
    Qisqartirilgan User ma'lumotlari (BarterSession kabi joylarda nested qilib ishlatish uchun)
    """
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'email', 'first_name', 'last_name', 'avatar', 'avatar_url',
            'barter_rating', 'trust_score'
        )

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_avatar_url(self, obj):
        if obj.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.avatar.url)
        return None


class PublicUserSerializer(serializers.ModelSerializer):
    """Public qidiruv va katalog uchun xavfsiz user ko'rinishi."""
    avatar_url = serializers.SerializerMethodField()
    skill_tests = SkillTestSerializer(many=True, read_only=True)
    portfolio_projects = PortfolioProjectSerializer(many=True, read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'first_name', 'last_name', 'avatar', 'avatar_url', 'bio',
            'barter_rating', 'freelance_rating', 'streak_days',
            'date_joined',
            'is_kyc_verified', 'skills_offered', 'skills_wanted',
            'location', 'availability', 'skill_tests', 'portfolio_projects'
        )

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_avatar_url(self, obj):
        if obj.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.avatar.url)
        return None


class UserSerializer(DjoserUserSerializer):
    """Foydalanuvchi ma'lumotlarini ko'rsatish uchun serializer"""
    skill_tests = SkillTestSerializer(many=True, read_only=True)
    portfolio_projects = PortfolioProjectSerializer(many=True, read_only=True)
    wallet_summary = serializers.SerializerMethodField()
    
    # 🔥 YANGI: Avatar URL (to'liq URL qaytarish uchun)
    avatar_url = serializers.SerializerMethodField()

    class Meta(DjoserUserSerializer.Meta):
        model = User
        # API orqali qaysi ma'lumotlarni ko'rsatish kerakligi
        fields = (
            'id', 'email', 'first_name', 'last_name', 'avatar', 'avatar_url', 'bio',
            'barter_rating', 'freelance_rating',
            'streak_days', 'date_joined', 'last_activity',
            'is_kyc_verified', 'is_two_factor_enabled', 'is_staff',
            # 🔥 QIDIRUV FILTRLARI UCHUN MAYDONLAR
            'skills_offered', 'skills_wanted', 'location', 'availability',
            'skill_tests', 'portfolio_projects', 'wallet_summary'
        )
        # Faqat o'qish uchun mo'ljallangan maydonlar
        read_only_fields = (
            'email', 'barter_rating', 'freelance_rating',
            'streak_days', 'date_joined', 'last_activity',
        )
        
    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_avatar_url(self, obj):
        if obj.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.avatar.url)
        return None

    @extend_schema_field(serializers.JSONField())
    def get_wallet_summary(self, obj):
        wallet = getattr(obj, 'wallet', None)
        if wallet is None:
            return None
        return {
            'time_tokens': str(wallet.time_tokens),
            'usd_balance': str(wallet.usd_balance),
            'frozen_usd': str(wallet.frozen_usd),
            'frozen_tokens': str(wallet.frozen_tokens),
        }


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ['id', 'reviewer', 'receiver', 'review_type', 'rating', 'comment', 'session', 'contract', 'created_at']
        read_only_fields = ['reviewer', 'created_at']

    def validate(self, data):
        request = self.context['request']
        session = data.get('session')
        contract = data.get('contract')

        # O'ziga o'zi baho bera olmaydi
        if data['receiver'] == request.user:
            raise ValidationError("O'zingizga baho bera olmaysiz.")

        # Yoki Sessiya, yoki Shartnoma bo'lishi shart
        if not session and not contract:
            raise ValidationError("Baho qaysi dars yoki shartnoma uchunligini ko'rsating.")

        if session and contract:
            raise ValidationError("Baho faqat bitta obyektga bog'lanishi kerak: session yoki contract.")

        if session:
            participants = {session.mentor_id, session.student_id}
            if request.user.id not in participants or data['receiver'].id not in participants:
                raise ValidationError("Siz faqat o'zingiz qatnashgan barter sessiyasi uchun baho bera olasiz.")

        if contract:
            participants = {contract.client_id, contract.freelancer_id}
            if request.user.id not in participants or data['receiver'].id not in participants:
                raise ValidationError("Siz faqat o'zingiz qatnashgan shartnoma uchun baho bera olasiz.")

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


class JWTLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class TwoFactorLoginVerifySerializer(serializers.Serializer):
    temp_token = serializers.CharField()
    code = serializers.CharField(max_length=6, min_length=6)


class JWTTokenPairSerializer(serializers.Serializer):
    requires_2fa = serializers.BooleanField(default=False)
    refresh = serializers.CharField()
    access = serializers.CharField()


class JWTTwoFactorChallengeSerializer(serializers.Serializer):
    requires_2fa = serializers.BooleanField(default=True)
    temp_token = serializers.CharField()


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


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
