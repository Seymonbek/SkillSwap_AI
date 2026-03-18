from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import User, Wallet, KYC, Review

# 1. User admini
@admin.register(User)
class UserAdmin(ModelAdmin):
    list_display = ('email', 'first_name', 'last_name', 'location', 'is_kyc_verified', 'streak_days')
    list_editable = ('is_kyc_verified',)
    search_fields = ('email', 'first_name', 'last_name', 'location')
    # 🔥 YANGI: skills, location, availability maydonlarini ko'rsatish
    fieldsets = (
        ('Asosiy ma\'lumotlar', {
            'fields': ('email', 'first_name', 'last_name', 'avatar', 'bio')
        }),
        ('Qidiruv filtrlari', {
            'fields': ('skills', 'location', 'availability'),
            'classes': ('collapse',),
        }),
        ('Reputatsiya', {
            'fields': ('barter_rating', 'freelance_rating', 'trust_score'),
        }),
        ('Xavfsizlik', {
            'fields': ('is_kyc_verified', 'is_two_factor_enabled'),
        }),
        ('Status', {
            'fields': ('is_active', 'is_staff', 'streak_days', 'last_activity'),
        }),
    )

# 2. Wallet (Hamyon) admini
@admin.register(Wallet)
class WalletAdmin(ModelAdmin):
    list_display = ('user', 'time_tokens', 'frozen_tokens', 'usd_balance', 'frozen_usd')
    search_fields = ('user__email',) # Userning emaili orqali hamyonni qidirish

# 3. KYC (Hujjatlarni tasdiqlash) admini
@admin.register(KYC)
class KYCAdmin(ModelAdmin):
    list_display = ('user', 'status', 'created_at')
    list_filter = ('status',) # Status bo'yicha (Pending, Approved, Rejected) filtrlash
    list_editable = ('status',) # Tezkor tasdiqlash uchun
    search_fields = ('user__email',)

# REPUTATSIYA (IZOHLAR VA BAHOLAR) ADMINI
@admin.register(Review)
class ReviewAdmin(ModelAdmin):
    list_display = ('reviewer', 'receiver', 'review_type', 'rating', 'short_comment', 'created_at')
    list_filter = ('review_type', 'rating', 'created_at')
    search_fields = ('reviewer__email', 'receiver__email', 'comment')

    # Izoh juda uzun bo'lib ketsa, admin panelda xunuk ko'rinmasligi uchun kesib ko'rsatamiz
    def short_comment(self, obj):
        return obj.comment[:30] + '...' if len(obj.comment) > 30 else obj.comment

    short_comment.short_description = "Izoh"