from django.core.mail import send_mail
from django.conf import settings
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import Notification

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
        3. Agar kerak bo'lsa Email yuboradi.
        """
        
        # 1. Bazaga saqlash
        notification = Notification.objects.create(
            recipient=user,
            title=title,
            message=message,
            notification_type=notification_type
        )

        # 2. WebSocket (Real-time Push)
        channel_layer = get_channel_layer()
        group_name = f"notifications_{user.id}"
        
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "send_notification", # consumers.py dagi metod nomi
                "data": {
                    "id": str(notification.id),
                    "title": title,
                    "message": message,
                    "created_at": str(notification.created_at)
                }
            }
        )

        # 3. Email yuborish (Agar muhim bo'lsa)
        # Buni keyinchalik Celery taskga o'tkazamiz
        if notification_type in ['SYSTEM', 'PAYMENT', 'DISPUTE']:
            try:
                send_mail(
                    subject=f"SkillSwap AI: {title}",
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=True,
                )
            except Exception:
                pass # Email ketmasa ham tizim to'xtamasligi kerak

        return notification