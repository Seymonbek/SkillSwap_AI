import json
from channels.generic.websocket import AsyncWebsocketConsumer

class NotificationConsumer(AsyncWebsocketConsumer):
    """
    Foydalanuvchiga real vaqtda xabarnoma (Push Notification) yuborish.
    Har bir user o'zining shaxsiy kanaliga (notifications_USERID) ulanadi.
    """
    async def connect(self):
        self.user = self.scope["user"]
        
        # Faqat ro'yxatdan o'tganlar uchun
        if not self.user.is_authenticated:
            await self.close()
            return

        self.group_name = f"notifications_{self.user.id}"

        # Guruhga qo'shamiz
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.accept()

    async def disconnect(self, close_code):
        # Guruhdan chiqaramiz
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )

    # Service dan kelgan xabarni userga yuborish
    async def send_notification(self, event):
        data = event['data']
        
        # JSON formatda yuboramiz
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'payload': data
        }))