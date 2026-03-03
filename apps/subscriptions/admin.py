from django.contrib import admin
from .models import SubscriptionPlan, UserSubscription


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'duration', 'is_active')
    prepopulated_fields = {'slug': ('name',)}  # Nom yozsa, slug avtomat yoziladi


@admin.register(UserSubscription)
class UserSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan', 'start_date', 'end_date', 'is_valid')
    list_filter = ('plan', 'is_active')
    search_fields = ('user__email',)

    # Admin qo'lda obuna muddatini uzaytirishi mumkin
    readonly_fields = ('start_date',)