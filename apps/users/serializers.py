from rest_framework import serializers
from djoser.serializers import UserSerializer as BaseUserCreateSerializer, UserCreateSerializer
from .models import User, Review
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


class UserSerializer(serializers.ModelSerializer):
    """Foydakanuvchi malumotlarini ko'rsatish uchun serializer"""
    class Meta:
        model = User
        # API orqali qaysi malumotlarni ko'rsatish kerakligi
        fields = (
            'id', 'email', 'first_name', 'last_name', 'avatar', 'bio',
            'barter_rating', 'freelance_rating',
            'streak_days', 'last_activity',  # <--- last_activity qo'shildi
            'is_kyc_verified'
        )
        # Faqat o'qish uchun mo'ljallangan maydonlar (User o'zi o'zgartira olmasin!)
        read_only_fields = (
            'email', 'barter_rating', 'freelance_rating',
            'streak_days', 'last_activity',  # <--- XAVFSIZLIK UCHUN SHU YERGA HAM QO'SHDIK
            'is_kyc_verified'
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