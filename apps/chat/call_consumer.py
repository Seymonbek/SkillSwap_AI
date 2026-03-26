import json
import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from .models import ChatRoom
from .call_models import VideoCall
from django.contrib.auth import get_user_model
from apps.common.models import AuditLog

User = get_user_model()

# Ringing timeout (30 soniya)
RINGING_TIMEOUT_SECONDS = 30


class CallConsumer(AsyncWebsocketConsumer):
    """
    WebRTC Signaling Consumer.

    Qo'llab-quvvatlaydi:
    ✅ Qo'ng'iroq boshlash / qabul qilish / rad etish / tugatish
    ✅ SDP Offer/Answer almashish
    ✅ ICE Candidate almashish
    ✅ Kamera/Mikrofon o'chirish/yoqish signali
    ✅ Ko'p qurilmali (multi-device) qo'llab-quvvatlash
    ✅ 30 soniya RINGING timeout → MISSED
    ✅ Room membership xavfsizlik tekshiruvi
    """

    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        self.user = self.scope["user"]
        self.call_group = f"call_{self.room_id}"
        self.ringing_task = None  # RINGING timeout uchun

        # ==========================================
        # 🔒 XAVFSIZLIK: Autentifikatsiya tekshiruvi
        # ==========================================
        if self.user.is_anonymous:
            await self.close(code=4001)
            return

        # ==========================================
        # 🔒 XAVFSIZLIK: Room a'zolik tekshiruvi
        # Begona foydalanuvchi signaling ga aralasha olmaydi
        # ==========================================
        is_member = await self.check_room_membership(self.room_id, self.user)
        if not is_member:
            await self.close(code=4003)
            return

        # ==========================================
        # 📱 KO'P QURILMA: User group ga ulanadi
        # Har bir user o'zining shaxsiy group'iga ham ulanadi
        # Shu orqali bir userning barcha qurilmalariga signal boradi
        # ==========================================
        self.user_group = f"call_user_{self.user.id}"

        await self.channel_layer.group_add(self.call_group, self.channel_name)
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        # Agar connect() da rad etilgan bo'lsa, call_group yo'q bo'lishi mumkin
        if not hasattr(self, 'call_group'):
            return

        # Timeout taskni bekor qilish
        if self.ringing_task and not self.ringing_task.done():
            self.ringing_task.cancel()

        # Guruhlardan chiqish
        await self.channel_layer.group_discard(self.call_group, self.channel_name)
        if hasattr(self, 'user_group'):
            await self.channel_layer.group_discard(self.user_group, self.channel_name)

    async def receive(self, text_data):
        """
        Frontenddan kelgan signallarni qayta ishlash.

        Qo'llab-quvvatlanadigan turlar:
        - call_initiate: Qo'ng'iroqni boshlash
        - call_accept: Qo'ng'iroqni qabul qilish
        - call_reject: Qo'ng'iroqni rad etish
        - call_end: Qo'ng'iroqni tugatish
        - offer: WebRTC SDP Offer
        - answer: WebRTC SDP Answer
        - ice_candidate: WebRTC ICE Candidate
        - toggle_media: Kamera/mikrofon o'chirish/yoqish
        """
        data = json.loads(text_data)
        signal_type = data.get('type')

        handlers = {
            'call_initiate': self._handle_call_initiate,
            'call_accept': self._handle_call_accept,
            'call_reject': self._handle_call_reject,
            'call_end': self._handle_call_end,
            'offer': self._handle_offer,
            'answer': self._handle_answer,
            'ice_candidate': self._handle_ice_candidate,
            'toggle_media': self._handle_toggle_media,
        }

        handler = handlers.get(signal_type)
        if handler:
            await handler(data)

    # ==========================================================
    # 📞 QO'NG'IROQ BOSHQARUVI
    # ==========================================================

    async def _handle_call_initiate(self, data):
        """
        Qo'ng'iroqni boshlash.
        1. Bazaga RINGING holat yozadi
        2. Qabul qiluvchiga "kiruvchi qo'ng'iroq" signali yuboradi
        3. 30 soniya timeout o'rnatadi
        """
        callee_id = data.get('callee_id')
        call_type = data.get('call_type', 'VIDEO')

        # Bazaga yozish
        call = await self.create_call(
            caller=self.user, callee_id=callee_id,
            room_id=self.room_id, call_type=call_type
        )

        if not call:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Qo\'ng\'iroqni yaratib bo\'lmadi. Foydalanuvchi topilmadi.'
            }))
            return

        self.current_call_id = str(call.id)

        # Qabul qiluvchiga signal yuborish (barchaga — ko'p qurilma)
        callee_group = f"call_user_{callee_id}"
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'incoming_call',
                'call_id': self.current_call_id,
                'caller_id': self.user.id,
                'caller_email': self.user.email,
                'caller_name': self.user.get_full_name() or self.user.email,
                'call_type': call_type,
                'room_id': str(self.room_id),
            }
        )

        # Shuningdek, callee ning shaxsiy kanaliga ham yuboramiz
        # (agar u hali call_group ga ulanmagan bo'lsa — masalan, notification sifatida)
        await self.channel_layer.group_send(
            callee_group,
            {
                'type': 'incoming_call',
                'call_id': self.current_call_id,
                'caller_id': self.user.id,
                'caller_email': self.user.email,
                'caller_name': self.user.get_full_name() or self.user.email,
                'call_type': call_type,
                'room_id': str(self.room_id),
            }
        )

        # ⏰ 30 soniya timeout o'rnatish
        self.ringing_task = asyncio.create_task(
            self._ringing_timeout(self.current_call_id)
        )

    async def _handle_call_accept(self, data):
        """
        Qo'ng'iroqni qabul qilish.
        1. Status → ACTIVE
        2. started_at vaqtini yozish
        3. Timeout ni bekor qilish
        """
        call_id = data.get('call_id') or getattr(self, 'current_call_id', None)
        if not call_id:
            return

        # Timeout bekor qilish
        if self.ringing_task and not self.ringing_task.done():
            self.ringing_task.cancel()

        await self.update_call_status(call_id, 'ACTIVE', set_started=True)

        # Caller ga "qabul qilindi" signalini yuborish
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'call_accepted',
                'call_id': call_id,
                'accepter_id': self.user.id,
                'accepter_email': self.user.email,
            }
        )

    async def _handle_call_reject(self, data):
        """Qo'ng'iroqni rad etish."""
        call_id = data.get('call_id') or getattr(self, 'current_call_id', None)
        if not call_id:
            return

        if self.ringing_task and not self.ringing_task.done():
            self.ringing_task.cancel()

        await self.update_call_status(call_id, 'REJECTED')

        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'call_rejected',
                'call_id': call_id,
                'rejecter_id': self.user.id,
            }
        )

    async def _handle_call_end(self, data):
        """Qo'ng'iroqni tugatish."""
        call_id = data.get('call_id') or getattr(self, 'current_call_id', None)
        if not call_id:
            return

        if self.ringing_task and not self.ringing_task.done():
            self.ringing_task.cancel()

        await self.update_call_status(call_id, 'ENDED', set_ended=True)

        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'call_ended',
                'call_id': call_id,
                'ender_id': self.user.id,
            }
        )

    # ==========================================================
    # 🔄 WebRTC SDP + ICE RELAY
    # ==========================================================

    async def _handle_offer(self, data):
        """WebRTC SDP Offer ni relay qilish"""
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'webrtc_offer',
                'sdp': data.get('sdp'),
                'sender_id': self.user.id,
            }
        )

    async def _handle_answer(self, data):
        """WebRTC SDP Answer ni relay qilish"""
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'webrtc_answer',
                'sdp': data.get('sdp'),
                'sender_id': self.user.id,
            }
        )

    async def _handle_ice_candidate(self, data):
        """WebRTC ICE Candidate ni relay qilish"""
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'webrtc_ice_candidate',
                'candidate': data.get('candidate'),
                'sender_id': self.user.id,
            }
        )

    # ==========================================================
    # 🎥 MEDIA TOGGLING (Kamera/Mikrofon)
    # ==========================================================

    async def _handle_toggle_media(self, data):
        """
        Kamera yoki mikrofon o'chirish/yoqish.
        Qarshi tomonga xabar yuboriladi (UI ni yangilashi uchun).
        """
        media_type = data.get('media_type')  # 'video' yoki 'audio'
        enabled = data.get('enabled', False)
        call_id = data.get('call_id') or getattr(self, 'current_call_id', None)

        # Bazada saqlab qo'yish
        if call_id:
            await self.update_media_state(call_id, self.user, media_type, enabled)

        # Qarshi tomonga signal yuborish
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'media_toggled',
                'user_id': self.user.id,
                'user_email': self.user.email,
                'media_type': media_type,
                'enabled': enabled,
            }
        )

    # ==========================================================
    # ⏰ RINGING TIMEOUT (30 soniya)
    # ==========================================================

    async def _ringing_timeout(self, call_id):
        """Agar 30 soniya ichida javob bo'lmasa, MISSED deb belgilaydi."""
        try:
            await asyncio.sleep(RINGING_TIMEOUT_SECONDS)

            # Hali ham RINGING bo'lsa, MISSED qilamiz
            is_still_ringing = await self.check_call_still_ringing(call_id)
            if is_still_ringing:
                await self.update_call_status(call_id, 'MISSED')

                await self.channel_layer.group_send(
                    self.call_group,
                    {
                        'type': 'call_missed',
                        'call_id': call_id,
                    }
                )
        except asyncio.CancelledError:
            pass  # Qo'ng'iroq qabul qilindi yoki rad etildi — timeout kerak emas

    # ==========================================================
    # 📤 FRONTENDGA YUBORISH METODLARI
    # ==========================================================

    async def incoming_call(self, event):
        """Kiruvchi qo'ng'iroq signali"""
        if event.get('caller_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'incoming_call',
                'call_id': event['call_id'],
                'caller_id': event['caller_id'],
                'caller_email': event['caller_email'],
                'caller_name': event['caller_name'],
                'call_type': event['call_type'],
                'room_id': event['room_id'],
            }))

    async def call_accepted(self, event):
        if event.get('accepter_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'call_accepted',
                'call_id': event['call_id'],
                'accepter_id': event['accepter_id'],
            }))

    async def call_rejected(self, event):
        if event.get('rejecter_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'call_rejected',
                'call_id': event['call_id'],
            }))

    async def call_ended(self, event):
        if event.get('ender_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'call_ended',
                'call_id': event['call_id'],
            }))

    async def call_missed(self, event):
        await self.send(text_data=json.dumps({
            'type': 'call_missed',
            'call_id': event['call_id'],
        }))

    async def webrtc_offer(self, event):
        if event.get('sender_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'offer',
                'sdp': event['sdp'],
                'sender_id': event['sender_id'],
            }))

    async def webrtc_answer(self, event):
        if event.get('sender_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'answer',
                'sdp': event['sdp'],
                'sender_id': event['sender_id'],
            }))

    async def webrtc_ice_candidate(self, event):
        if event.get('sender_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'ice_candidate',
                'candidate': event['candidate'],
                'sender_id': event['sender_id'],
            }))

    async def media_toggled(self, event):
        if event.get('user_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'media_toggled',
                'user_id': event['user_id'],
                'user_email': event['user_email'],
                'media_type': event['media_type'],
                'enabled': event['enabled'],
            }))

    # ==========================================================
    # 🗃️ BAZA BILAN ISHLAYDIGAN FUNKSIYALAR
    # ==========================================================

    @database_sync_to_async
    def check_room_membership(self, room_id, user):
        """Room a'zoligini tekshirish — xavfsizlik"""
        try:
            room = ChatRoom.objects.get(id=room_id)
            return room.participants.filter(id=user.id).exists()
        except ChatRoom.DoesNotExist:
            return False

    @database_sync_to_async
    def create_call(self, caller, callee_id, room_id, call_type):
        """Yangi qo'ng'iroq yaratish"""
        try:
            callee = User.objects.get(id=callee_id)
            room = ChatRoom.objects.get(id=room_id)

            # Xavfsizlik: callee ham shu roomda bormi?
            if not room.participants.filter(id=callee.id).exists():
                return None

            call = VideoCall.objects.create(
                caller=caller,
                callee=callee,
                room=room,
                call_type=call_type,
                status='RINGING',
            )

            # Bildirishnoma yuborish
            from apps.notifications.services import NotificationService
            NotificationService.send_notification(
                user=callee,
                title=f"📞 Kiruvchi {call.get_call_type_display()}",
                message=f"{caller.get_full_name() or caller.email} sizga qo'ng'iroq qilmoqda.",
                notification_type='CHAT',
                action_url=f"/chat?room={room_id}",
                entity_type='video_call',
                entity_id=call.id,
            )

            AuditLog.objects.create(
                actor=caller,
                action='SENSITIVE',
                target_model='VideoCall',
                target_id=str(call.id),
                details={'event': 'call_initiated', 'call_type': call_type}
            )

            return call
        except (User.DoesNotExist, ChatRoom.DoesNotExist):
            return None

    @database_sync_to_async
    def update_call_status(self, call_id, new_status, set_started=False, set_ended=False):
        """Qo'ng'iroq holatini yangilash"""
        try:
            call = VideoCall.objects.get(id=call_id)
            call.status = new_status
            update_fields = ['status']

            if set_started:
                call.started_at = timezone.now()
                update_fields.append('started_at')

            if set_ended:
                call.ended_at = timezone.now()
                update_fields.append('ended_at')

            call.save(update_fields=update_fields)
            AuditLog.objects.create(
                actor=self.user,
                action='SENSITIVE',
                target_model='VideoCall',
                target_id=str(call.id),
                details={'event': f'call_status_{new_status.lower()}'}
            )
            return call
        except VideoCall.DoesNotExist:
            return None

    @database_sync_to_async
    def check_call_still_ringing(self, call_id):
        """Qo'ng'iroq hali ham RINGING holatidaligini tekshirish"""
        try:
            call = VideoCall.objects.get(id=call_id)
            return call.status == 'RINGING'
        except VideoCall.DoesNotExist:
            return False

    @database_sync_to_async
    def update_media_state(self, call_id, user, media_type, enabled):
        """Kamera/mikrofon holatini bazada saqlash"""
        try:
            call = VideoCall.objects.get(id=call_id)
            if user.id == call.caller_id:
                if media_type == 'video':
                    call.caller_video_enabled = enabled
                elif media_type == 'audio':
                    call.caller_audio_enabled = enabled
            elif user.id == call.callee_id:
                if media_type == 'video':
                    call.callee_video_enabled = enabled
                elif media_type == 'audio':
                    call.callee_audio_enabled = enabled
            call.save()
        except VideoCall.DoesNotExist:
            pass
