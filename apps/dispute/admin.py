from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline
from .models import Dispute, DisputeEvidence

class DisputeEvidenceInline(TabularInline):
    model = DisputeEvidence
    extra = 0
    readonly_fields = ('uploader', 'file', 'description', 'created_at')
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

@admin.register(Dispute)
class DisputeAdmin(ModelAdmin):
    list_display = ('title_or_target', 'contract', 'initiator', 'status', 'resolution', 'created_at')
    list_filter = ('status', 'resolution', 'created_at')
    search_fields = ('initiator__email', 'contract__id')
    readonly_fields = ('contract', 'session', 'initiator', 'reason', 'created_at', 'updated_at')
    
    inlines = [DisputeEvidenceInline]

    actions = ['resolve_refund_client', 'resolve_release_freelancer', 'resolve_split_50_50']

    def title_or_target(self, obj):
        return str(obj)
    title_or_target.short_description = "Nizo Predmeti"

    @admin.action(description="Resolution: Mijozga pulni qaytarish (REFUND_CLIENT)")
    def resolve_refund_client(self, request, queryset):
        for dispute in queryset:
            from .services import DisputeResolutionService
            DisputeResolutionService.resolve_dispute(
                dispute.id,
                'REFUND_CLIENT',
            )
            dispute.admin_comment = "Admin orqali hal qilindi."
            dispute.save(update_fields=['admin_comment'])

    @admin.action(description="Resolution: Frilanserga pulni o'tkazish (RELEASE_FREELANCER)")
    def resolve_release_freelancer(self, request, queryset):
        for dispute in queryset:
            from .services import DisputeResolutionService
            DisputeResolutionService.resolve_dispute(
                dispute.id,
                'RELEASE_FREELANCER',
            )
            dispute.admin_comment = "Admin orqali hal qilildi."
            dispute.save(update_fields=['admin_comment'])

    @admin.action(description="Resolution: 50/50 bo'lish (SPLIT_50_50)")
    def resolve_split_50_50(self, request, queryset):
        for dispute in queryset:
            from .services import DisputeResolutionService
            if dispute.contract:
                total_amount = dispute.contract.total_amount
                refund_amount = total_amount / 2
                release_amount = total_amount - refund_amount
                DisputeResolutionService.resolve_dispute(
                    dispute.id,
                    'SPLIT',
                    refund_amount=refund_amount,
                    release_amount=release_amount,
                )
                dispute.admin_comment = "Admin tomonidan 50/50 split bilan hal qilindi."
                dispute.save(update_fields=['admin_comment'])
