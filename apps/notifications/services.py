from django.core.mail import send_mail
from django.conf import settings
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from celery import shared_task
from .models import Notification


@shared_task
def send_email_async(subject, message, recipient_email):
    """
    Email yuborishni orqa fonda (background) bajaradi.
    Asosiy API javob berishini kutib o'tirmaydi — tezlik uchun muhim!
    """
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=True,
        )
    except Exception:
        pass


class NotificationService:
    """
    Barcha xabarnomalar markazi.
    Hech qachon view'larda send_mail() ni to'g'ridan-to'g'ri chaqirmang!
    Faqat shu servisdan foydalaning.
    """

    @staticmethod
    def send_notification(
        user,
        title,
        message,
        notification_type='SYSTEM',
        action_url=None,
        entity_type=None,
        entity_id=None,
    ):
        """
        Universal xabar yuborish funksiyasi.
        1. Bazaga saqlaydi.
        2. WebSocket orqali userga jonli ko'rsatadi.
        3. Agar kerak bo'lsa Email yuboradi (Celery orqali async).
        """
        
        # 1. Bazaga saqlash
        notification = Notification.objects.create(
            recipient=user,
            title=title,
            message=message,
            notification_type=notification_type,
            action_url=action_url,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
        )

        # 2. WebSocket (Real-time Push)
        try:
            channel_layer = get_channel_layer()
            group_name = f"notifications_{user.id}"
            
            async_to_sync(channel_layer.group_send)(
                group_name,
                {
                    "type": "send_notification",
                    "data": {
                        "id": str(notification.id),
                        "title": title,
                        "message": message,
                        "notification_type": notification.notification_type,
                        "action_url": notification.action_url,
                        "entity_type": notification.entity_type,
                        "entity_id": notification.entity_id,
                        "is_read": notification.is_read,
                        "created_at": str(notification.created_at)
                    }
                }
            )
        except Exception:
            pass  # WebSocket ulanmagan bo'lsa ham tizim ishlasin

        # 3. Email yuborish (Celery orqali — asinxron, tez!)
        if notification_type in ['SYSTEM', 'PAYMENT', 'DISPUTE']:
            send_email_async.delay(
                subject=f"SkillSwap AI: {title}",
                message=message,
                recipient_email=user.email,
            )

        return notification
