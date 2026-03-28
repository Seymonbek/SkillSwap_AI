import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from .models import ChatRoom, Message
from django.contrib.auth import get_user_model

User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):
    """
    Real-time chat consumer.
    Qo'llab-quvvatlaydi:
    - Xabar yuborish/qabul qilish
    - Typing indicator (yozayotgan signal)
    - Online/Offline status
    - Read receipts (o'qildi bildirishi)
    - Fayl xabarlari (file URL)
    """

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

        # 🟢 Xonadagi barchaga "onlayn bo'ldi" deb xabar berish
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'user_status',
                'user_id': self.user.id,
                'user_email': self.user.email,
                'status': 'online'
            }
        )

    async def disconnect(self, close_code):
        """Foydalanuvchi chiqqanda"""
        # Agar connect() da rad etilgan bo'lsa, room_group_name yo'q bo'lishi mumkin
        if not hasattr(self, 'room_group_name'):
            return

        # 🔴 Xonadagi barchaga "oflayn bo'ldi" deb xabar berish
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'user_status',
                'user_id': self.user.id,
                'user_email': self.user.email,
                'status': 'offline'
            }
        )

        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        """
        Frontenddan kelgan xabarni qayta ishlash.
        Qo'llab-quvvatlanadigan turlar:
        - {"type": "message", "message": "Salom!", "message_type": "TEXT"}
        - {"type": "message", "message": "", "message_type": "IMAGE", "file_url": "..."}
        - {"type": "typing", "is_typing": true}
        - {"type": "read", "message_id": "uuid"}
        """
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': "Yaroqsiz JSON format."
            }))
            return

        msg_type = data.get('type', 'message')

        if msg_type == 'message':
            await self._handle_message(data)
        elif msg_type == 'typing':
            await self._handle_typing(data)
        elif msg_type in ('read', 'read_receipt'):
            await self._handle_read(data)

    # =============================================
    # XABAR YUBORISH
    # =============================================
    async def _handle_message(self, data):
        message_content = data.get("message")
        if message_content in (None, ''):
            message_content = data.get("content", "")
        message_type = data.get("message_type", "TEXT")
        file_url = data.get("file_url", None)

        if not message_content and not file_url:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': "Bo'sh xabar yuborib bo'lmaydi."
            }))
            return

        # Xabarni bazaga saqlash
        new_msg = await self.save_message(
            self.room_id, self.user, message_content, message_type, file_url
        )

        # Xonadagi barchaga jonli yuborish
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',
                'message_id': str(new_msg.id),
                'room_id': str(new_msg.room_id),
                'message': message_content,
                'content': new_msg.content,
                'message_type': message_type,
                'file_url': file_url,
                'file_name': new_msg.file.name.split('/')[-1] if new_msg.file else None,
                'sender_email': self.user.email,
                'sender_id': self.user.id,
                'sender_detail': {
                    'id': self.user.id,
                    'first_name': self.user.first_name,
                    'last_name': self.user.last_name,
                    'avatar_url': self.user.avatar.url if getattr(self.user, 'avatar', None) else None,
                },
                'created_at': new_msg.created_at.isoformat()
            }
        )

    # =============================================
    # TYPING INDICATOR
    # =============================================
    async def _handle_typing(self, data):
        is_typing = data.get("is_typing", False)

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'typing_indicator',
                'user_id': self.user.id,
                'user_email': self.user.email,
                'is_typing': is_typing
            }
        )

    # =============================================
    # READ RECEIPTS
    # =============================================
    async def _handle_read(self, data):
        message_id = data.get("message_id")
        if message_id:
            await self.mark_message_read(message_id, self.user)

            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'read_receipt',
                    'message_id': message_id,
                    'reader_id': self.user.id,
                    'reader_email': self.user.email,
                    'read_at': str(timezone.now())
                }
            )

    # =============================================
    # FRONTENDGA YUBORISH METODLARI
    # =============================================
    async def chat_message(self, event):
        """Xabarni Frontendga yuborish"""
        await self.send(text_data=json.dumps({
            'type': 'message',
            'message_id': event['message_id'],
            'room_id': event.get('room_id'),
            'message': event['message'],
            'content': event.get('content', event['message']),
            'message_type': event['message_type'],
            'file_url': event.get('file_url'),
            'file_name': event.get('file_name'),
            'sender_email': event['sender_email'],
            'sender_id': event['sender_id'],
            'sender_detail': event.get('sender_detail'),
            'created_at': event['created_at']
        }))

    async def typing_indicator(self, event):
        """Typing signalini Frontendga yuborish"""
        # O'zi yozayotganga ko'rsatmaymiz
        if event['user_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'typing',
                'user_id': event['user_id'],
                'user_email': event['user_email'],
                'is_typing': event['is_typing']
            }))

    async def user_status(self, event):
        """Online/Offline statusni Frontendga yuborish"""
        if event['user_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'status',
                'user_id': event['user_id'],
                'user_email': event['user_email'],
                'status': event['status']
            }))

    async def read_receipt(self, event):
        """Read receipt ni Frontendga yuborish"""
        if event['reader_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'read_receipt',
                'message_id': event['message_id'],
                'reader_id': event['reader_id'],
                'reader_email': event['reader_email'],
                'read_at': event['read_at']
            }))

    # =============================================
    # BAZA BILAN ISHLAYDIGAN FUNKSIYALAR
    # =============================================
    @database_sync_to_async
    def check_membership(self, room_id, user):
        try:
            room = ChatRoom.objects.get(id=room_id)
            return room.participants.filter(id=user.id).exists()
        except ChatRoom.DoesNotExist:
            return False

    @database_sync_to_async
    def save_message(self, room_id, user, content, message_type='TEXT', file_url=None):
        room = ChatRoom.objects.get(id=room_id)
        return Message.objects.create(
            room=room,
            sender=user,
            content=content,
            message_type=message_type,
            # file maydoni faqat REST API orqali yuklanadi, WebSocket orqali faqat URL keladi
        )

    @database_sync_to_async
    def mark_message_read(self, message_id, user):
        """Xabarni o'qildi deb belgilash (faqat boshqa userning xabarini)"""
        try:
            msg = Message.objects.get(id=message_id)
            if msg.sender != user and not msg.is_read:
                msg.is_read = True
                msg.read_at = timezone.now()
                msg.save(update_fields=['is_read', 'read_at'])
        except Message.DoesNotExist:
            pass
