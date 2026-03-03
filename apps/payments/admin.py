from django.contrib import admin
from django.utils.html import format_html
from .models import PaymentTransaction

@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    # 1. Ro'yxatda nimalar ko'rinib turishi kerak?
    list_display = (
        'user',
        'amount_display',
        'transaction_type',
        'status_colored',
        'payment_method',
        'created_at'
    )

    # 2. Filtrlash (O'ng tomonda chiqadigan menyu)
    list_filter = (
        'status',
        'transaction_type',
        'payment_method',
        'currency',
        'created_at'
    )

    # 3. Qidiruv (Tepadagi search)
    search_fields = (
        'user__email',            # Email bo'yicha
        'user__first_name',       # Ism bo'yicha
        'provider_transaction_id',# Stripe ID bo'yicha (Mijoz chek tashlasa topish uchun)
        'id'                      # Bizning ID bo'yicha
    )

    # 4. XAVFSIZLIK: Admin hech narsani o'zgartira olmasligi kerak!
    readonly_fields = (
        'user', 'amount', 'currency', 'transaction_type',
        'status', 'payment_method', 'provider_transaction_id',
        'description', 'created_at', 'updated_at'
    )

    # Sana bo'yicha kamayish tartibida (Eng yangisi tepada)
    ordering = ('-created_at',)

    # 5. Chiroyli ko'rinish uchun funksiyalar
    def amount_display(self, obj):
        """Pulni chiroyli ko'rsatish: $100.00"""
        return f"{obj.amount} {obj.currency}"
    amount_display.short_description = "Summa"

    def status_colored(self, obj):
        """Statusni rangli qilish (Yashil/Qizil/Sariq)"""
        colors = {
            'success': 'green',
            'pending': 'orange',
            'failed': 'red',
            'refunded': 'blue',
        }
        color = colors.get(obj.status, 'black')
        # HTML kod qaytaradi (Xavotir olma, Django admin buni tushunadi)
        return format_html(
            '<b style="color: {};">{}</b>',
            color,
            obj.get_status_display()
        )
    status_colored.short_description = "Holat"

    # 6. O'chirishni taqiqlash (Audit uchun tarix o'chmasligi kerak)
    def has_delete_permission(self, request, obj=None):
        return False

    # 7. Yangi qo'shishni taqiqlash (Faqat API orqali tushishi kerak)
    def has_add_permission(self, request):
        return False