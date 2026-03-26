from celery import shared_task
from django.utils import timezone
from django.contrib.auth import get_user_model
from datetime import timedelta
from apps.notifications.services import NotificationService

User = get_user_model()

@shared_task
def check_user_streaks():
    """
    Har tun ishlaydi. Kecha kirmaganlarning streakini 0 qiladi
    """
    yesterday = timezone.now().date() - timedelta(days=1)

    # Kimning oxirgi faolligi kechadan ham oldin bo'lsa, uning streak'i uzilgan.
    lazy_users = User.objects.filter(
        last_activity__date__lt=yesterday,
        streak_days__gt=0
    )

    count = 0
    for user in lazy_users:
        old_streak = user.streak_days

        # Jazolaymiz
        user.streak_days = 0
        user.save(update_fields=['streak_days'])

        # Xabar beramiz
        try:
            NotificationService.send_notification(
                user=user,
                title="Olovingiz o'chdi",
                message=f"Siz kecha kirmadingiz va {old_streak} kunlik streakingizni yo'qotdingiz. Bugun kirib yangisini boshlang!",
                notification_type='SYSTEM'
            )
        except:
            pass

        count += 1

    return f"{count} ta foydalanuvchi streaki 0 ga tushutildi."


@shared_task
def update_user_activity_and_streak(user_id):
    """
    Bu robot orqa fonda (background) ishlaydi.
    API javob berishini kutib o'tirmaydi.
    """
    try:
        user = User.objects.get(id=user_id)
        now = timezone.now()

        # Olov (Streak) mantiqimiz...
        if not user.last_activity or user.last_activity.date() < now.date():
            if user.last_activity and user.last_activity.date() == (now - timedelta(days=1)).date():
                user.streak_days += 1
            else:
                user.streak_days = 1

            user.last_activity = now
            user.save(update_fields=['last_activity', 'streak_days'])

        else:
            # Shunchaki vaqtni yangilash
            user.last_activity = now
            user.save(update_fields=['last_activity'])

    except User.DoesNotExist:
        pass
