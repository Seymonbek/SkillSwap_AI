from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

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
