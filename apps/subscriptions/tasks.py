from celery import shared_task
from django.utils import timezone
from .models import UserSubscription
from apps.notifications.services import NotificationService


@shared_task
def check_expired_subscriptions():
    """
    Har kuni ishlaydi: Muddati o'tgan obunalarni topib, o'chiradi.
    """
    now = timezone.now()

    # 1. Muddati o'tgan, lekin hali tizimda "Active" turganlarni topamiz
    expired_subs = UserSubscription.objects.filter(
        end_date__lt=now,  # End date hozirgi vaqtdan kichik (o'tib ketgan)
        is_active=True
    )

    count = 0
    for sub in expired_subs:
        # 2. Deaktivatsiya qilamiz
        sub.is_active = False
        sub.save()

        # 3. Userga xabar yuboramiz
        try:
            NotificationService.send_notification(
                user=sub.user,
                title="Obuna muddati tugadi ⚠️",
                message=f"Sizning '{sub.plan.name}' tarifingiz muddati tugadi. Iltimos, yangilang.",
                notification_type='warning'
            )
        except:
            pass

        count += 1

    return f"{count} ta obuna muddati tugatildi."