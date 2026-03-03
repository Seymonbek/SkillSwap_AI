import json
from channels.generic.websocket import AsyncWebsocketConsumer


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        # User login qilgan bo'lishi shart
        self.user = self.scope["user"]

        if not self.user.is_authenticated:
            await self.close()
            return

        # Har bir user uchun shaxsiy kanal: "user_1", "user_55"
        self.group_name = f"user_{self.user.id}"

        # Kanalga ulanamiz
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.accept()

    async def disconnect(self, close_code):
        # Kanaldan chiqamiz
        if self.user.is_authenticated:
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )

    # Xabar kelganda ishlaydigan funksiya (Service dan chaqiriladi)
    async def send_notification_event(self, event):
        # Frontendga JSON yuboramiz
        await self.send(text_data=json.dumps(event["data"]))