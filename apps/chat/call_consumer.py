import asyncio
import json
from urllib.parse import urlencode

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import models, transaction
from django.utils import timezone

from apps.common.models import AuditLog
from .call_models import VideoCall
from .models import ChatRoom

User = get_user_model()

# Ringing timeout (30 soniya)
RINGING_TIMEOUT_SECONDS = 30
CALL_SIGNAL_TTL_SECONDS = 120
MAX_BUFFERED_ICE_CANDIDATES = 30
ACTIVE_BARTER_SESSION_STATUSES = ['PENDING', 'SCHEDULED', 'CONFIRMED', 'IN_PROGRESS']


def _offer_cache_key(room_id):
    return f"call:{room_id}:offer"


def _answer_cache_key(room_id):
    return f"call:{room_id}:answer"


def _ice_cache_key(room_id):
    return f"call:{room_id}:ice"


def _clear_call_signal_cache(room_id):
    room_id = str(room_id)
    cache.delete_many([
        _offer_cache_key(room_id),
        _answer_cache_key(room_id),
        _ice_cache_key(room_id),
    ])


def _resolve_barter_session_id_for_room(room):
    barter_session = getattr(room, 'barter_session', None)
    if barter_session and barter_session.status in ACTIVE_BARTER_SESSION_STATUSES:
        return str(barter_session.id)

    participant_ids = list(room.participants.values_list('id', flat=True))
    if len(participant_ids) != 2:
        return None

    from apps.barter.models import BarterSession

    session = (
        BarterSession.objects.filter(
            (
                models.Q(mentor_id=participant_ids[0], student_id=participant_ids[1]) |
                models.Q(mentor_id=participant_ids[1], student_id=participant_ids[0])
            ),
            status__in=ACTIVE_BARTER_SESSION_STATUSES,
        )
        .order_by(
            models.Case(
                models.When(status='IN_PROGRESS', then=0),
                models.When(status='CONFIRMED', then=1),
                models.When(status='SCHEDULED', then=2),
                models.When(status='PENDING', then=3),
                default=4,
                output_field=models.IntegerField(),
            ),
            'scheduled_time',
            '-created_at',
        )
        .first()
    )
    return str(session.id) if session else None


def _build_call_action_url(room, session_id=None):
    params = {'room': str(room.id)}
    resolved_session_id = session_id or _resolve_barter_session_id_for_room(room)
    if resolved_session_id:
        params['session'] = str(resolved_session_id)
    return f"/video?{urlencode(params)}"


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
        self.ringing_task = None

        if self.user.is_anonymous:
            await self.close(code=4001)
            return

        is_member = await self.check_room_membership(self.room_id, self.user)
        if not is_member:
            await self.close(code=4003)
            return

        self.user_group = f"call_user_{self.user.id}"

        await self.channel_layer.group_add(self.call_group, self.channel_name)
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        await self.accept()
        await self.bootstrap_call_state()

    async def disconnect(self, close_code):
        if not hasattr(self, 'call_group'):
            return

        if self.ringing_task and not self.ringing_task.done():
            self.ringing_task.cancel()

        await self.channel_layer.group_discard(self.call_group, self.channel_name)
        if hasattr(self, 'user_group'):
            await self.channel_layer.group_discard(self.user_group, self.channel_name)

    async def receive(self, text_data):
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

    async def _handle_call_initiate(self, data):
        callee_id = data.get('callee_id')
        call_type = data.get('call_type', 'VIDEO')
        session_id = data.get('session_id')

        call = await self.create_call(
            caller=self.user,
            callee_id=callee_id,
            room_id=self.room_id,
            call_type=call_type,
            session_id=session_id,
        )

        if not call:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Qo\'ng\'iroqni yaratib bo\'lmadi. Foydalanuvchi topilmadi.'
            }))
            return

        self.current_call_id = str(call.id)
        incoming_payload = {
            'type': 'incoming_call',
            'call_id': self.current_call_id,
            'caller_id': self.user.id,
            'caller_email': self.user.email,
            'caller_name': self.user.get_full_name() or self.user.email,
            'call_type': call_type,
            'room_id': str(self.room_id),
        }

        await self.channel_layer.group_send(self.call_group, incoming_payload)
        await self.channel_layer.group_send(f"call_user_{callee_id}", incoming_payload)

        if call.status == 'RINGING' and (not self.ringing_task or self.ringing_task.done()):
            self.ringing_task = asyncio.create_task(self._ringing_timeout(self.current_call_id))

    async def _handle_call_accept(self, data):
        call_id = data.get('call_id') or getattr(self, 'current_call_id', None)
        if not call_id:
            return

        if self.ringing_task and not self.ringing_task.done():
            self.ringing_task.cancel()

        await self.update_call_status(call_id, 'ACTIVE', set_started=True)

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
        call_id = data.get('call_id') or getattr(self, 'current_call_id', None)

        if self.ringing_task and not self.ringing_task.done():
            self.ringing_task.cancel()

        if call_id:
            await self.update_call_status(call_id, 'ENDED', set_ended=True)

        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'call_ended',
                'call_id': call_id,
                'ender_id': self.user.id,
            }
        )

    async def _handle_offer(self, data):
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'webrtc_offer',
                'sdp': data.get('sdp'),
                'sender_id': self.user.id,
            }
        )
        cache.set(
            _offer_cache_key(self.room_id),
            {
                'sdp': data.get('sdp'),
                'sender_id': self.user.id,
            },
            CALL_SIGNAL_TTL_SECONDS,
        )

    async def _handle_answer(self, data):
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'webrtc_answer',
                'sdp': data.get('sdp'),
                'sender_id': self.user.id,
            }
        )
        cache.set(
            _answer_cache_key(self.room_id),
            {
                'sdp': data.get('sdp'),
                'sender_id': self.user.id,
            },
            CALL_SIGNAL_TTL_SECONDS,
        )

    async def _handle_ice_candidate(self, data):
        await self.channel_layer.group_send(
            self.call_group,
            {
                'type': 'webrtc_ice_candidate',
                'candidate': data.get('candidate'),
                'sender_id': self.user.id,
            }
        )
        cached_candidates = cache.get(_ice_cache_key(self.room_id), [])
        cached_candidates = [
            item for item in cached_candidates
            if not (
                item.get('sender_id') == self.user.id and
                item.get('candidate') == data.get('candidate')
            )
        ]
        cached_candidates.append({
            'candidate': data.get('candidate'),
            'sender_id': self.user.id,
        })
        cache.set(
            _ice_cache_key(self.room_id),
            cached_candidates[-MAX_BUFFERED_ICE_CANDIDATES:],
            CALL_SIGNAL_TTL_SECONDS,
        )

    async def _handle_toggle_media(self, data):
        media_type = data.get('media_type')
        enabled = data.get('enabled', False)
        call_id = data.get('call_id') or getattr(self, 'current_call_id', None)

        if call_id:
            await self.update_media_state(call_id, self.user, media_type, enabled)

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

    async def _ringing_timeout(self, call_id):
        try:
            await asyncio.sleep(RINGING_TIMEOUT_SECONDS)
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
            pass

    async def incoming_call(self, event):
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

    async def bootstrap_call_state(self):
        call_state = await self.ensure_room_call(self.room_id, self.user.id)
        if not call_state:
            return

        self.current_call_id = call_state['call_id']

        if call_state.get('created'):
            incoming_payload = {
                'type': 'incoming_call',
                'call_id': call_state['call_id'],
                'caller_id': call_state['caller_id'],
                'caller_email': call_state['caller_email'],
                'caller_name': call_state['caller_name'],
                'call_type': call_state['call_type'],
                'room_id': call_state['room_id'],
            }
            await self.channel_layer.group_send(self.call_group, incoming_payload)
            await self.channel_layer.group_send(
                f"call_user_{call_state['callee_id']}",
                incoming_payload,
            )
            self.ringing_task = asyncio.create_task(self._ringing_timeout(self.current_call_id))

        if call_state.get('auto_accepted'):
            await self.channel_layer.group_send(
                self.call_group,
                {
                    'type': 'call_accepted',
                    'call_id': call_state['call_id'],
                    'accepter_id': self.user.id,
                    'accepter_email': self.user.email,
                }
            )

        await self._send_buffered_signals()

    async def _send_buffered_signals(self):
        offer = cache.get(_offer_cache_key(self.room_id))
        if offer and offer.get('sender_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'offer',
                'sdp': offer['sdp'],
                'sender_id': offer['sender_id'],
            }))

        answer = cache.get(_answer_cache_key(self.room_id))
        if answer and answer.get('sender_id') != self.user.id:
            await self.send(text_data=json.dumps({
                'type': 'answer',
                'sdp': answer['sdp'],
                'sender_id': answer['sender_id'],
            }))

        for candidate in cache.get(_ice_cache_key(self.room_id), []):
            if candidate.get('sender_id') == self.user.id:
                continue
            await self.send(text_data=json.dumps({
                'type': 'ice_candidate',
                'candidate': candidate['candidate'],
                'sender_id': candidate['sender_id'],
            }))

    @database_sync_to_async
    def check_room_membership(self, room_id, user):
        try:
            room = ChatRoom.objects.get(id=room_id)
            return room.participants.filter(id=user.id).exists()
        except ChatRoom.DoesNotExist:
            return False

    @database_sync_to_async
    def create_call(self, caller, callee_id, room_id, call_type, session_id=None):
        try:
            callee = User.objects.get(id=callee_id)
            with transaction.atomic():
                room = ChatRoom.objects.select_for_update().get(id=room_id)
                if not room.participants.filter(id=callee.id).exists():
                    return None

                existing_call = (
                    VideoCall.objects.select_for_update()
                    .filter(room=room, status__in=['RINGING', 'ACTIVE'])
                    .order_by('-created_at')
                    .first()
                )
                if existing_call and {existing_call.caller_id, existing_call.callee_id} == {caller.id, callee.id}:
                    return existing_call

                call = VideoCall.objects.create(
                    caller=caller,
                    callee=callee,
                    room=room,
                    call_type=call_type,
                    status='RINGING',
                )

                from apps.notifications.services import NotificationService
                NotificationService.send_notification(
                    user=callee,
                    title=f"📞 Kiruvchi {call.get_call_type_display()}",
                    message=f"{caller.get_full_name() or caller.email} sizga qo'ng'iroq qilmoqda.",
                    notification_type='CHAT',
                    action_url=_build_call_action_url(room, session_id=session_id),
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
    def ensure_room_call(self, room_id, user_id):
        try:
            with transaction.atomic():
                room = ChatRoom.objects.select_for_update().get(id=room_id)
                participant_ids = list(room.participants.values_list('id', flat=True))
                if user_id not in participant_ids:
                    return None

                other_ids = [participant_id for participant_id in participant_ids if participant_id != user_id]
                if len(other_ids) != 1:
                    return None

                user = User.objects.get(id=user_id)
                callee = User.objects.get(id=other_ids[0])
                active_call = (
                    VideoCall.objects.select_for_update()
                    .select_related('caller', 'callee', 'room')
                    .filter(room=room, status__in=['RINGING', 'ACTIVE'])
                    .order_by('-created_at')
                    .first()
                )

                created = False
                auto_accepted = False

                if active_call is None:
                    active_call = VideoCall.objects.create(
                        caller=user,
                        callee=callee,
                        room=room,
                        call_type='VIDEO',
                        status='RINGING',
                    )
                    created = True

                    from apps.notifications.services import NotificationService
                    NotificationService.send_notification(
                        user=callee,
                        title=f"📞 Kiruvchi {active_call.get_call_type_display()}",
                        message=f"{user.get_full_name() or user.email} sizga qo'ng'iroq qilmoqda.",
                        notification_type='CHAT',
                        action_url=_build_call_action_url(room),
                        entity_type='video_call',
                        entity_id=active_call.id,
                    )
                    AuditLog.objects.create(
                        actor=user,
                        action='SENSITIVE',
                        target_model='VideoCall',
                        target_id=str(active_call.id),
                        details={'event': 'call_bootstrap_initiated', 'call_type': active_call.call_type}
                    )
                elif active_call.status == 'RINGING' and active_call.callee_id == user_id:
                    active_call.status = 'ACTIVE'
                    update_fields = ['status']
                    if active_call.started_at is None:
                        active_call.started_at = timezone.now()
                        update_fields.append('started_at')
                    active_call.save(update_fields=update_fields)
                    AuditLog.objects.create(
                        actor=user,
                        action='SENSITIVE',
                        target_model='VideoCall',
                        target_id=str(active_call.id),
                        details={'event': 'call_auto_accepted'}
                    )
                    auto_accepted = True

                return {
                    'call_id': str(active_call.id),
                    'caller_id': active_call.caller_id,
                    'caller_email': active_call.caller.email,
                    'caller_name': active_call.caller.get_full_name() or active_call.caller.email,
                    'callee_id': active_call.callee_id,
                    'call_type': active_call.call_type,
                    'room_id': str(room.id),
                    'created': created,
                    'auto_accepted': auto_accepted,
                }
        except (ChatRoom.DoesNotExist, User.DoesNotExist):
            return None

    @database_sync_to_async
    def update_call_status(self, call_id, new_status, set_started=False, set_ended=False):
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
            if new_status in ['ENDED', 'MISSED', 'REJECTED']:
                _clear_call_signal_cache(call.room_id)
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
        try:
            call = VideoCall.objects.get(id=call_id)
            return call.status == 'RINGING'
        except VideoCall.DoesNotExist:
            return False

    @database_sync_to_async
    def update_media_state(self, call_id, user, media_type, enabled):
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
