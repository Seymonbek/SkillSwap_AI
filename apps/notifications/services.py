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
    def send_notification(user, title, message, notification_type='SYSTEM'):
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
            notification_type=notification_type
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