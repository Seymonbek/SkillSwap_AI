from django.contrib import admin
from unfold.admin import ModelAdmin
from django.db import transaction
from .models import PaymentTransaction, PayoutRequest
from apps.notifications.services import NotificationService

@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(ModelAdmin):
    list_display = ('user', 'transaction_type', 'amount', 'status', 'created_at')
    list_filter = ('transaction_type', 'status', 'created_at')
    search_fields = ('user__email', 'provider_transaction_id')
    readonly_fields = ('user', 'amount', 'currency', 'transaction_type', 'status', 'provider_transaction_id', 'payment_method', 'description', 'related_contract', 'created_at')

    def has_add_permission(self, request):
        return False # Tranzaksiyalar faqat kod orqali yaratiladi

@admin.register(PayoutRequest)
class PayoutRequestAdmin(ModelAdmin):
    list_display = ('user', 'amount', 'method', 'status', 'created_at')
    list_filter = ('status', 'method', 'created_at')
    search_fields = ('user__email', 'details')
    
    actions = ['approve_payout', 'reject_payout']

    @admin.action(description="Tanlangan so'rovlarni tasdiqlash (To'lash)")
    def approve_payout(self, request, queryset):
        for payout in queryset:
            if payout.status == 'PENDING':
                with transaction.atomic():
                    payout.status = 'PAID'
                    payout.save(update_fields=['status'])
                    PaymentTransaction.objects.create(
                        user=payout.user,
                        amount=payout.amount,
                        transaction_type='withdrawal',
                        status='success',
                        description=f"Pul yechish: {payout.method}"
                    )
                    NotificationService.send_notification(
                        user=payout.user,
                        title="Payout tasdiqlandi",
                        message=f"${payout.amount} payout so'rovingiz tasdiqlandi.",
                        notification_type='PAYMENT',
                        action_url='/wallet/payouts',
                        entity_type='payout_request',
                        entity_id=payout.id,
                    )

    @admin.action(description="Tanlangan so'rovlarni rad etish")
    def reject_payout(self, request, queryset):
        for payout in queryset:
            if payout.status == 'PENDING':
                with transaction.atomic():
                    wallet = payout.user.wallet
                    wallet.usd_balance += payout.amount
                    wallet.save(update_fields=['usd_balance'])
                    payout.status = 'REJECTED'
                    payout.save(update_fields=['status'])
                    NotificationService.send_notification(
                        user=payout.user,
                        title="Payout rad etildi",
                        message=f"${payout.amount} payout so'rovingiz rad etildi va balansga qaytarildi.",
                        notification_type='PAYMENT',
                        action_url='/wallet/payouts',
                        entity_type='payout_request',
                        entity_id=payout.id,
                    )
