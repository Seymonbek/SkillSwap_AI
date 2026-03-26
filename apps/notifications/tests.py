from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.notifications.services import NotificationService

User = get_user_model()


class NotificationServiceTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='notify@skillswap.ai',
            password='NotifyPass123!',
        )

    def test_notification_stores_action_metadata(self):
        notification = NotificationService.send_notification(
            user=self.user,
            title='Yangi shartnoma',
            message='Shartnoma tayyor bo‘ldi.',
            notification_type='FREELANCE',
            action_url='/contracts/123',
            entity_type='contract',
            entity_id='123',
        )

        self.assertEqual(notification.action_url, '/contracts/123')
        self.assertEqual(notification.entity_type, 'contract')
        self.assertEqual(notification.entity_id, '123')
