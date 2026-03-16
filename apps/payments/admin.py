from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import PaymentTransaction, PayoutRequest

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
                # Bu yerda Stripe Connect API chaqiriladi (Real loyihada)
                # Hozircha shunchaki statusni o'zgartiramiz
                payout.status = 'PAID'
                payout.save()
                
                # Tranzaksiya tarixiga yozamiz
                PaymentTransaction.objects.create(
                    user=payout.user,
                    amount=payout.amount,
                    transaction_type='withdrawal',
                    status='success',
                    description=f"Pul yechish: {payout.method}"
                )

    @admin.action(description="Tanlangan so'rovlarni rad etish")
    def reject_payout(self, request, queryset):
        for payout in queryset:
            if payout.status == 'PENDING':
                payout.status = 'REJECTED'
                payout.save()
                
                # Pulni user balansiga qaytarish kerak (Agar yechib olingan bo'lsa)
                # Hozircha bu logika PayoutService da bo'lishi kerak
                pass