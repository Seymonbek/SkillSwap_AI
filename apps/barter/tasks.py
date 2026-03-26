from celery import shared_task
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import F
from decimal import Decimal
from datetime import timedelta
from apps.notifications.services import NotificationService
from apps.barter.matchmaking import AIMatchmakingService

User = get_user_model()


@shared_task
def update_user_embedding_task(user_id):
    """
    Foydalanuvchi profili o'zgarganda embeddingni yangilaydi.
    """
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return "user_not_found"

    try:
        AIMatchmakingService.update_user_embedding(user)
        return "embedding_updated"
    except Exception:
        return "embedding_update_failed"


@shared_task
def freeze_inactive_tokens():
    """
    🧊 TOKEN FREEZE (Soft Degradation) — Har hafta ishlaydi.
    
    Harakatsiz foydalanuvchilarning tokenlarini YO'QOTMAYDI (Burn),
    balki MUZLATADI (Freeze). Foydalanuvchi qaytib kelganda
    "Reaktivatsiya" orqali tokenlarini qaytarib olishi mumkin.
    
    Bu psixologik jihatdan xavfsiz: foydalanuvchi kasal bo'lib 2 oy
    kirmasa, tokenlari butunlay yo'qolmaydi, faqat vaqtincha muzlaydi.

    Qoidalar:
    - 30 kun kirmaganlardan tokenlarning 10% muzlatiladi
    - 60 kun kirmaganlardan 25% muzlatiladi
    - 90+ kun kirmaganlardan 50% muzlatiladi
    """
    now = timezone.now()
    frozen_count = 0

    tiers = [
        (90, Decimal('0.50')),   # 90+ kun → 50%
        (60, Decimal('0.25')),   # 60+ kun → 25%
        (30, Decimal('0.10')),   # 30+ kun → 10%
    ]

    for days, freeze_rate in tiers:
        cutoff = now - timedelta(days=days)
        inactive_users = User.objects.filter(
            is_active=True,
            last_activity__lt=cutoff,
            wallet__time_tokens__gt=0
        ).select_related('wallet')

        for user in inactive_users.iterator():
            try:
                wallet = user.wallet
                freeze_amount = (wallet.time_tokens * freeze_rate).quantize(Decimal('1'))

                if freeze_amount <= 0:
                    continue

                # Tokenlarni yoqmasdan MUZLATAMIZ
                wallet.time_tokens = F('time_tokens') - freeze_amount
                wallet.frozen_tokens = F('frozen_tokens') + freeze_amount
                wallet.save(update_fields=['time_tokens', 'frozen_tokens'])
                frozen_count += 1

                NotificationService.send_notification(
                    user=user,
                    title="🧊 Tokenlaringiz muzlatildi",
                    message=f"Siz {days}+ kun faol bo'lmagansiz. {freeze_amount} ta tokeningiz muzlatildi. "
                            f"Xavotir olmang — ular yo'qolmagan! Platformaga qaytib keling va "
                            f"tokenlaringizni reaktivatsiya qiling.",
                    notification_type='SYSTEM'
                )
            except Exception:
                continue

    return f"{frozen_count} ta foydalanuvchining tokenlari muzlatildi (Freeze)."
