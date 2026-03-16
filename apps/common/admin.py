from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import PlatformSettings, AuditLog

@admin.register(PlatformSettings)
class PlatformSettingsAdmin(ModelAdmin):
    fieldsets = (
        ("Asosiy Komissiyalar", {
            "fields": ("freelance_commission_default", "freelance_commission_pro", "barter_commission", "premium_job_cost")
        }),
        ("Fayl va Media (Storage Bankruptcy)", {
            "fields": ("max_submission_file_mb", "max_dispute_evidence_mb", "media_retention_days")
        }),
        ("Token Freeze (Anti-Inflyatsiya)", {
            "fields": ("token_reactivation_fee",)
        }),
    )

    # Faqat bitta yozuv bo'lishi kerak, shuning uchun qo'shish va o'chirishni taqiqlaymiz
    def has_add_permission(self, request):
        # Agar allaqachon bitta bo'lsa, boshqa qo'shib bo'lmaydi
        if PlatformSettings.objects.exists():
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(AuditLog)
class AuditLogAdmin(ModelAdmin):
    list_display = ('actor', 'action', 'target_model', 'ip_address', 'timestamp')
    list_filter = ('action', 'timestamp')
    search_fields = ('actor__email', 'ip_address', 'target_model')
    readonly_fields = ('actor', 'action', 'target_model', 'target_id', 'ip_address', 'user_agent', 'details', 'timestamp')

    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False