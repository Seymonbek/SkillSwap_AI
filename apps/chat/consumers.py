import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import ChatRoom, Message
from django.contrib.auth import get_user_model

User = get_user_model()

class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """Foydalanuvchi chatga kirganda ishlaydi"""
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        self.room_group_name = f"chat_{self.room_id}"
        self.user = self.scope["user"]

        # Xavfsizlik: Faqat a'zo bo'lganlar kira olsin
        if self.user.is_anonymous:
            await self.close()
            return

        # Tekshiruv: User rostdan ham shu xonaga a'zomi
        is_member = await self.check_membership(self.room_id, self.user)
        if not is_member:
            await self.close()
            return

        # Kanalga ulanish
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        """Foydalanuvchi chiqqanda"""
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        """Xabar kelganda ishlaydi"""
        data = json.loads(text_data)
        message_content = data["message"]

        # Xabarni bazaga saqlash
        new_msg = await self.save_message(self.room_id, self.user, message_content)

        # Xonadagi barchaga o'zimga ham jonli yuborish
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',
                'message': message_content,
                'sender_email': self.user.email,
                'sender_id': self.user.id,
                'created_at': str(new_msg.created_at)
            }
        )

    async def chat_message(self, event):
        """Xabarni Frontendga yuborish"""
        await self.send(text_data=json.dumps({
            'message': event['message'],
            'sender_email': event['sender_email'],
            'sender_id': event['sender_id'],
            'created_at': event['created_at']
        }))

    # BAZA BILAN ISHLAYDIGAN YORDAMCHI FUNKSIYALAR
    # (Asinxron rejimda baza bilan to'g'ridan-to'g'ri ishlab bo'lmaydi,
    # shuning uchun @database_sync_to_async ishlatamiz)

    @database_sync_to_async
    def check_membership(self, room_id, user):
        try:
            room = ChatRoom.objects.get(id=room_id)
            return room.participants.filter(id=user.id).exists()
        except ChatRoom.DoesNotExist:
            return False

    @database_sync_to_async
    def save_message(self, room_id, user, content):
        room = ChatRoom.objects.get(id=room_id)
        return Message.objects.create(room=room, sender=user, content=content)