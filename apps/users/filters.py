import django_filters
from django.contrib.auth import get_user_model

User = get_user_model()

class UserFilter(django_filters.FilterSet):
    """
    Foydalanuvchilarni aqlli filtrlash (Mentorlar va Frilanserlarni) aqilli filtrlash
    """
    # Narx bo'yicha (Masalan: soatiga qancha oladi? Hozircha reyting bo'yicha qilamiz)
    min_barter_rating = django_filters.NumberFilter(field_name='barter_rating', lookup_expr='gte')
    min_freelance_rating = django_filters.NumberFilter(field_name='freelance_rating', lookup_expr='gte')

    # Premium userlarni ajratib olish (Obunasi borlar)
    is_premium = django_filters.BooleanFilter(method='filter_premium')

    class Meta:
        model = User
        fields = ['is_kyc_verified'] # KYC tasdiqlanganmi?

    def filter_premium(self, queryset, name, value):
        """Faqat aktiv obunasi bor 'Premium' userlarni qaytaradi"""
        if value:
            return queryset.filter(subscriptions__is_active=True).distinct()
        return queryset