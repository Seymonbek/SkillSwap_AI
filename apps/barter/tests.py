from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


class BarterSessionTest(TestCase):
    """Barter sessiya modeli testlari."""

    def setUp(self):
        self.student = User.objects.create_user(
            email='talaba@skillswap.ai',
            password='TestPass123!'
        )
        self.mentor = User.objects.create_user(
            email='ustoz@skillswap.ai',
            password='TestPass123!'
        )

    def test_barter_session_creation(self):
        """Barter sessiyasi to'g'ri yaratilishi kerak."""
        from apps.barter.models import BarterSession

        session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='Python Asoslari',
            scheduled_time=timezone.now(),
            token_cost=10,
            status='PENDING'
        )
        self.assertEqual(session.student, self.student)
        self.assertEqual(session.mentor, self.mentor)
        self.assertEqual(session.token_cost, 10)
        self.assertEqual(session.status, 'PENDING')

    def test_barter_session_has_new_fields(self):
        """Yangi qo'shilgan maydonlar mavjud bo'lishi kerak."""
        from apps.barter.models import BarterSession

        session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='Django REST Framework',
            scheduled_time=timezone.now(),
            token_cost=20,
            status='SCHEDULED'
        )
        self.assertIsNone(session.started_at)
        self.assertIsNone(session.ended_at)
        self.assertEqual(session.earned_tokens, 0)
        self.assertEqual(session.status, 'SCHEDULED')

    def test_barter_session_str(self):
        """BarterSession str representation to'g'ri bo'lishi kerak."""
        from apps.barter.models import BarterSession

        session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='React Native',
            scheduled_time=timezone.now(),
            token_cost=15,
        )
        result = str(session)
        self.assertIn('React Native', result)
