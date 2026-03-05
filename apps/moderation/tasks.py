from celery import shared_task
from django.contrib.auth import get_user_model
from apps.moderation.reputation import ReputationBridgeService
from apps.moderation.services import FraudDetectionService
from apps.notifications.services import NotificationService

User = get_user_model()


@shared_task
def recalculate_trust_score_for_user(user_id):
    """
    ⚡ EVENT-DRIVEN: Bitta foydalanuvchining Trust Score'ini qayta hisoblaydi.
    Bu funksiya Review yaratilganda yoki KYC tasdiqlanganda signal orqali chaqiriladi.
    Shunda bazaga yuklama 24 soatga teng taqsimlanadi.
    """
    try:
        user = User.objects.get(id=user_id, is_active=True)
        old_score = user.trust_score
        new_score = ReputationBridgeService.calculate_trust_score(user)

        if old_score != new_score:
            user.trust_score = new_score
            user.save(update_fields=['trust_score'])
            return f"{user.email}: {old_score} → {new_score}"
    except User.DoesNotExist:
        pass
    return "No change"


@shared_task
def recalculate_trust_scores():
    """
    Har kuni ishlaydi — LEKIN ENDI BATCH REJIMDA.
    10 million userni birdaniga emas, 500 talik guruhda (chunk) hisoblaydi.
    Bu PostgreSQL'ni LOCK qilmaydi va sayt qotib qolmaydi.
    """
    import time

    users = User.objects.filter(is_active=True).values_list('id', flat=True)
    total = users.count()
    updated = 0
    batch_size = 500  # Har safar 500 tadan hisoblaydi

    for i in range(0, total, batch_size):
        batch_ids = list(users[i:i + batch_size])

        for user_id in batch_ids:
            try:
                user = User.objects.get(id=user_id)
                old_score = user.trust_score
                new_score = ReputationBridgeService.calculate_trust_score(user)

                if old_score != new_score:
                    user.trust_score = new_score
                    user.save(update_fields=['trust_score'])
                    updated += 1
            except Exception:
                continue

        # Har batch orasida 0.5 soniya pauza — DB ga "nafas olish" imkoni
        time.sleep(0.5)

    return f"{updated}/{total} ta foydalanuvchining Trust Score'i yangilandi (Batch)."


@shared_task
def run_fraud_detection():
    """
    Har soatda barcha faol foydalanuvchilarni tekshiradi.
    Shubhali harakat topilsa, adminga xabar beradi.
    """
    from django.utils import timezone
    from datetime import timedelta

    # Faqat oxirgi 2 soatda faol bo'lgan userlarnigina tekshiramiz (optimallashtirish)
    recent = timezone.now() - timedelta(hours=2)
    active_users = User.objects.filter(
        is_active=True,
        last_activity__gte=recent
    )

    flagged = 0
    for user in active_users.iterator():
        try:
            alerts = FraudDetectionService.detect_suspicious_activity(user)
            if alerts:
                flagged += 1
                # Adminlarga xabar yuboramiz
                admin_users = User.objects.filter(is_staff=True)
                for admin in admin_users:
                    alert_messages = "\n".join([f"⚠️ [{a['severity']}] {a['message']}" for a in alerts])
                    NotificationService.send_notification(
                        user=admin,
                        title=f"🚨 Shubhali harakat: {user.email}",
                        message=f"Foydalanuvchi: {user.email}\nTrust Score: {user.trust_score}\n\n{alert_messages}",
                        notification_type='SYSTEM'
                    )
        except Exception:
            continue

    return f"{flagged} ta shubhali foydalanuvchi topildi."
