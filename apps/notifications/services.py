from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from .models import Notification

# BU YERDA ORTIQCHA IMPORT YO'Q! ✅

class NotificationService:
    @staticmethod
    def send_notification(user, title, message, notification_type='info', link=None):
        """
        1. Bazaga saqlaydi.
        2. WebSocket orqali jonli yuboradi.
        """
        # 1. Bazaga yozish (History)
        notification = Notification.objects.create(
            user=user,
            title=title,
            message=message,
            notification_type=notification_type,
            link=link
        )

        # 2. WebSocket orqali yuborish (Real-time)
        channel_layer = get_channel_layer()
        group_name = f"user_{user.id}"

        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "send_notification_event",
                "data": {
                    "id": notification.id,
                    "title": notification.title,
                    "message": notification.message,
                    "type": notification.notification_type,
                    "created_at": str(notification.created_at)
                }
            }
        )

        return notification