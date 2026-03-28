from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.barter.models import BarterSession
from apps.chat.call_consumer import _build_call_action_url
from apps.chat.models import ChatRoom, Message
from apps.chat.call_models import VideoCall

User = get_user_model()


class ChatAccessTest(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.user = User.objects.create_user(
            email='chat-user@skillswap.ai',
            password='ChatPass123!',
            first_name='Chat',
        )
        self.other = User.objects.create_user(
            email='chat-other@skillswap.ai',
            password='OtherPass123!',
            first_name='Other',
        )
        self.stranger = User.objects.create_user(
            email='chat-stranger@skillswap.ai',
            password='StrangerPass123!',
            first_name='Stranger',
        )
        self.room = ChatRoom.objects.create(name='Private room')
        self.room.participants.add(self.user, self.other)
        Message.objects.create(room=self.room, sender=self.other, content='Hello')
        self.client_api.force_authenticate(self.user)

    def test_room_list_hides_sensitive_nested_fields(self):
        response = self.client_api.get('/api/v1/chat/rooms/')

        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.data)
        participant = response.data['results'][0]['participants'][0]
        self.assertNotIn('email', participant)
        self.assertNotIn('is_staff', participant)

    def test_mark_read_for_non_member_is_forbidden(self):
        self.room.participants.remove(self.user)
        response = self.client_api.post(f'/api/v1/chat/messages/mark-read/?room_id={self.room.id}')

        self.assertEqual(response.status_code, 403)

    def test_call_history_hides_sensitive_nested_fields(self):
        VideoCall.objects.create(
            caller=self.user,
            callee=self.other,
            room=self.room,
            call_type='VIDEO',
            status='ENDED',
        )

        response = self.client_api.get(f'/api/v1/chat/calls/room-history/?room_id={self.room.id}')

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('email', response.data[0]['caller_detail'])
        self.assertNotIn('is_staff', response.data[0]['caller_detail'])

    def test_can_create_direct_room_with_participant_ids(self):
        response = self.client_api.post('/api/v1/chat/rooms/', {
            'participant_ids': [self.other.id],
            'is_group': False,
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data['participants']), 2)

    def test_direct_room_creation_reuses_existing_room(self):
        existing_room = ChatRoom.objects.create(
            name='Existing DM',
            is_group=False,
            can_add_participants=False,
        )
        existing_room.participants.add(self.user, self.other)

        response = self.client_api.post('/api/v1/chat/rooms/', {
            'participant_ids': [self.other.id],
            'is_group': False,
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(str(response.data['id']), str(existing_room.id))

    def test_can_create_direct_room_with_user_id_alias(self):
        response = self.client_api.post('/api/v1/chat/rooms/', {
            'user_id': self.other.id,
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data['participants']), 2)

    def test_can_create_direct_room_with_target_user_id_alias(self):
        response = self.client_api.post('/api/v1/chat/rooms/', {
            'target_user_id': self.other.id,
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data['participants']), 2)

    def test_target_user_id_reuses_existing_direct_room_and_preserves_history(self):
        existing_room = ChatRoom.objects.create(
            name='Existing DM',
            is_group=False,
            can_add_participants=False,
        )
        existing_room.participants.add(self.user, self.other)
        Message.objects.create(room=existing_room, sender=self.other, content='Oldingi xabar')

        response = self.client_api.post('/api/v1/chat/rooms/', {
            'target_user_id': self.other.id,
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(str(response.data['id']), str(existing_room.id))

        history_response = self.client_api.get(f'/api/v1/chat/messages/?room_id={existing_room.id}')
        self.assertEqual(history_response.status_code, 200)
        self.assertEqual(len(history_response.data['results']), 1)
        self.assertEqual(history_response.data['results'][0]['content'], 'Oldingi xabar')

    def test_can_send_message_via_rest_endpoint(self):
        response = self.client_api.post('/api/v1/chat/messages/', {
            'room': str(self.room.id),
            'content': 'REST orqali salom',
            'message_type': 'TEXT',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['content'], 'REST orqali salom')
        self.assertEqual(response.data['sender'], self.user.id)
        self.assertEqual(str(response.data['room']), str(self.room.id))

    def test_room_messages_list_only_returns_member_messages(self):
        response = self.client_api.get(f'/api/v1/chat/messages/?room_id={self.room.id}')

        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.data)
        self.assertEqual(len(response.data['results']), 1)

    def test_mark_read_returns_updated_message_ids(self):
        unread = Message.objects.create(room=self.room, sender=self.other, content='Unread again')
        response = self.client_api.post(f'/api/v1/chat/messages/mark-read/?room_id={self.room.id}')

        self.assertEqual(response.status_code, 200)
        self.assertIn(str(unread.id), response.data['updated_message_ids'])

    def test_call_action_url_includes_barter_session_when_room_is_linked(self):
        room = ChatRoom.objects.create(
            name='Barter session room',
            is_group=False,
            can_add_participants=False,
        )
        room.participants.add(self.user, self.other)
        session = BarterSession.objects.create(
            student=self.user,
            mentor=self.other,
            topic='Python barter',
            scheduled_time=timezone.now() + timezone.timedelta(hours=1),
            chat_room=room,
        )

        action_url = _build_call_action_url(room)

        self.assertEqual(action_url, f"/video?room={room.id}&session={session.id}")
