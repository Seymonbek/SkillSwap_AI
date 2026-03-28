from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from decimal import Decimal
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.users.models import Wallet
from apps.barter.models import BarterSession, MentorshipRequest
from apps.barter.services import BarterSessionService
from apps.dispute.models import Dispute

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
        session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='React Native',
            scheduled_time=timezone.now(),
            token_cost=15,
        )
        result = str(session)
        self.assertIn('React Native', result)


class BarterSessionServiceTest(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            email='student-barter@skillswap.ai',
            password='TestPass123!'
        )
        self.mentor = User.objects.create_user(
            email='mentor-barter@skillswap.ai',
            password='TestPass123!'
        )
        self.student_wallet = self.student.wallet
        self.student_wallet.time_tokens = Decimal('100.00')
        self.student_wallet.save(update_fields=['time_tokens'])
        self.mentor_wallet = self.mentor.wallet
        self.mentor_wallet.time_tokens = Decimal('0.00')
        self.mentor_wallet.save(update_fields=['time_tokens'])
        self.session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='System design',
            scheduled_time=timezone.now(),
            status='IN_PROGRESS',
        )
        self.session.started_at = timezone.now() - timezone.timedelta(minutes=30)
        self.session.save(update_fields=['started_at'])

    def test_complete_session_transfers_tokens(self):
        BarterSessionService.complete_session(self.session, self.mentor)

        self.student_wallet.refresh_from_db()
        self.mentor_wallet.refresh_from_db()
        self.session.refresh_from_db()

        self.assertEqual(self.session.status, 'COMPLETED')
        self.assertEqual(self.session.earned_tokens, 30)
        self.assertEqual(self.student_wallet.time_tokens, Decimal('70.00'))
        self.assertEqual(self.mentor_wallet.time_tokens, Decimal('30.00'))

    def test_complete_session_requires_enough_student_tokens(self):
        self.student_wallet.time_tokens = Decimal('5.00')
        self.student_wallet.save(update_fields=['time_tokens'])

        with self.assertRaises(ValidationError):
            BarterSessionService.complete_session(self.session, self.student)


class BarterSessionApiFlowTest(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.student = User.objects.create_user(
            email='api-student@skillswap.ai',
            password='TestPass123!',
        )
        self.mentor = User.objects.create_user(
            email='api-mentor@skillswap.ai',
            password='TestPass123!',
        )
        self.client_api.force_authenticate(self.student)
        self.session_payload = {
            'mentor': str(self.mentor.id),
            'topic': 'Python mentoring',
            'scheduled_time': (timezone.now() + timezone.timedelta(hours=2)).isoformat(),
            'duration_minutes': 60,
        }

    def test_session_full_lifecycle(self):
        create_response = self.client_api.post('/api/v1/barter/sessions/', self.session_payload, format='json')
        self.assertEqual(create_response.status_code, 201)

        session_id = create_response.data['id']
        session = BarterSession.objects.get(id=session_id)
        self.assertEqual(session.status, 'PENDING')
        self.assertIsNotNone(session.chat_room_id)

        mentor_api = APIClient()
        mentor_api.force_authenticate(self.mentor)
        confirm_response = mentor_api.post(f'/api/v1/barter/sessions/{session_id}/confirm_session/')
        self.assertEqual(confirm_response.status_code, 200)

        session.refresh_from_db()
        self.assertEqual(session.status, 'CONFIRMED')

    def test_student_can_cancel_pending_session(self):
        create_response = self.client_api.post('/api/v1/barter/sessions/', self.session_payload, format='json')
        self.assertEqual(create_response.status_code, 201)
        session_id = create_response.data['id']

        cancel_response = self.client_api.post(f'/api/v1/barter/sessions/{session_id}/cancel_session/')
        self.assertEqual(cancel_response.status_code, 200)
        self.assertEqual(cancel_response.data['status'], 'CANCELLED')

    def test_confirmed_session_can_start_without_payload(self):
        create_response = self.client_api.post('/api/v1/barter/sessions/', self.session_payload, format='json')
        self.assertEqual(create_response.status_code, 201)
        session_id = create_response.data['id']

        mentor_api = APIClient()
        mentor_api.force_authenticate(self.mentor)
        confirm_response = mentor_api.post(f'/api/v1/barter/sessions/{session_id}/confirm_session/')
        self.assertEqual(confirm_response.status_code, 200)

        session = BarterSession.objects.get(id=session_id)
        session.scheduled_time = timezone.now() + timezone.timedelta(minutes=10)
        session.save(update_fields=['scheduled_time'])

        start_response = self.client_api.post(f'/api/v1/barter/sessions/{session_id}/start_session/', {}, format='json')
        self.assertEqual(start_response.status_code, 200)

        session.refresh_from_db()
        self.assertEqual(session.status, 'IN_PROGRESS')
        self.assertIsNotNone(session.started_at)

    def test_confirmed_session_cannot_start_too_early(self):
        create_response = self.client_api.post('/api/v1/barter/sessions/', self.session_payload, format='json')
        self.assertEqual(create_response.status_code, 201)
        session_id = create_response.data['id']

        mentor_api = APIClient()
        mentor_api.force_authenticate(self.mentor)
        confirm_response = mentor_api.post(f'/api/v1/barter/sessions/{session_id}/confirm_session/')
        self.assertEqual(confirm_response.status_code, 200)

        start_response = self.client_api.post(f'/api/v1/barter/sessions/{session_id}/start_session/', {}, format='json')
        self.assertEqual(start_response.status_code, 400)
        self.assertIn("erta", str(start_response.data['error']).lower())

    def test_cannot_create_session_with_self_as_mentor(self):
        self.client_api.force_authenticate(self.student)
        response = self.client_api.post('/api/v1/barter/sessions/', {
            **self.session_payload,
            'mentor': str(self.student.id),
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_update_session_endpoint_is_not_allowed(self):
        create_response = self.client_api.post('/api/v1/barter/sessions/', self.session_payload, format='json')
        self.assertEqual(create_response.status_code, 201)
        session_id = create_response.data['id']

        response = self.client_api.patch(
            f'/api/v1/barter/sessions/{session_id}/',
            {'topic': 'Changed topic'},
            format='json',
        )
        self.assertEqual(response.status_code, 405)


class MentorshipApiFlowTest(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            email='mentorship-student@skillswap.ai',
            password='TestPass123!',
        )
        self.mentor = User.objects.create_user(
            email='mentorship-mentor@skillswap.ai',
            password='TestPass123!',
        )
        self.student_api = APIClient()
        self.mentor_api = APIClient()
        self.student_api.force_authenticate(self.student)
        self.mentor_api.force_authenticate(self.mentor)

    def test_mentorship_request_lifecycle(self):
        create_response = self.student_api.post('/api/v1/barter/mentorship/', {
            'mentor': str(self.mentor.id),
            'message': 'Menga Python backend bo‘yicha mentorlik kerak.',
            'duration_months': 2,
        }, format='json')
        self.assertEqual(create_response.status_code, 201)

        mentorship_id = create_response.data['id']
        mentorship = MentorshipRequest.objects.get(id=mentorship_id)
        self.assertEqual(mentorship.status, 'NEGOTIATING')
        self.assertIsNotNone(mentorship.chat_room_id)

        negotiate_response = self.student_api.post(
            f'/api/v1/barter/mentorship/{mentorship_id}/negotiate/',
            {'schedule': ['Mon 10:00', 'Wed 14:00']},
            format='json',
        )
        self.assertEqual(negotiate_response.status_code, 200)

        accept_response = self.mentor_api.post(f'/api/v1/barter/mentorship/{mentorship_id}/accept/')
        self.assertEqual(accept_response.status_code, 200)
        mentorship.refresh_from_db()
        self.assertEqual(mentorship.status, 'ACCEPTED')

    def test_mentorship_accept_can_use_proposed_schedule_payload(self):
        create_response = self.student_api.post('/api/v1/barter/mentorship/', {
            'mentor': str(self.mentor.id),
            'message': 'Schedule payload bilan accept flow test.',
            'duration_months': 2,
        }, format='json')
        self.assertEqual(create_response.status_code, 201)

        mentorship_id = create_response.data['id']
        negotiate_response = self.mentor_api.post(
            f'/api/v1/barter/mentorship/{mentorship_id}/negotiate/',
            {'proposed_schedule': ['2026-03-28T16:00:00+05:00']},
            format='json',
        )
        self.assertEqual(negotiate_response.status_code, 200)

        accept_response = self.mentor_api.post(
            f'/api/v1/barter/mentorship/{mentorship_id}/accept/',
            {'proposed_schedule': ['2026-03-28T16:00:00+05:00']},
            format='json',
        )
        self.assertEqual(accept_response.status_code, 200)
        mentorship = MentorshipRequest.objects.get(id=mentorship_id)
        self.assertEqual(mentorship.status, 'ACCEPTED')
        self.assertEqual(mentorship.proposed_schedule, ['2026-03-28T16:00:00+05:00'])

    def test_duplicate_active_mentorship_request_is_blocked(self):
        payload = {
            'mentor': str(self.mentor.id),
            'message': 'Birinchi mentorlik so‘rovi yetarlicha uzun matn bilan.',
            'duration_months': 1,
        }
        first = self.student_api.post('/api/v1/barter/mentorship/', payload, format='json')
        second = self.student_api.post('/api/v1/barter/mentorship/', payload, format='json')

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 400)

    def test_student_can_cancel_negotiating_request(self):
        create_response = self.student_api.post('/api/v1/barter/mentorship/', {
            'mentor': str(self.mentor.id),
            'message': 'Menga frontend mentorlik kerak, cancel flow test.',
            'duration_months': 1,
        }, format='json')
        self.assertEqual(create_response.status_code, 201)

        mentorship_id = create_response.data['id']
        cancel_response = self.student_api.post(f'/api/v1/barter/mentorship/{mentorship_id}/cancel/')
        self.assertEqual(cancel_response.status_code, 200)

        mentorship = MentorshipRequest.objects.get(id=mentorship_id)
        self.assertEqual(mentorship.status, 'CANCELLED')

    def test_update_mentorship_endpoint_is_not_allowed(self):
        create_response = self.student_api.post('/api/v1/barter/mentorship/', {
            'mentor': str(self.mentor.id),
            'message': 'Menga backend mentorlik kerak.',
            'duration_months': 1,
        }, format='json')
        self.assertEqual(create_response.status_code, 201)

        mentorship_id = create_response.data['id']
        response = self.student_api.patch(
            f'/api/v1/barter/mentorship/{mentorship_id}/',
            {'message': 'Updated'},
            format='json',
        )
        self.assertEqual(response.status_code, 405)


class BarterDisputeFlowTest(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            email='student-dispute@skillswap.ai',
            password='TestPass123!',
        )
        self.mentor = User.objects.create_user(
            email='mentor-dispute@skillswap.ai',
            password='TestPass123!',
        )
        self.student.wallet.time_tokens = Decimal('20.00')
        self.student.wallet.save(update_fields=['time_tokens'])
        self.mentor.wallet.time_tokens = Decimal('0.00')
        self.mentor.wallet.save(update_fields=['time_tokens'])
        self.session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='Dispute ready session',
            scheduled_time=timezone.now() - timezone.timedelta(hours=2),
            status='IN_PROGRESS',
            started_at=timezone.now() - timezone.timedelta(minutes=10),
        )
        BarterSessionService.complete_session(self.session, self.mentor)
        self.api = APIClient()
        self.api.force_authenticate(self.student)

    def test_create_barter_dispute(self):
        response = self.api.post('/api/v1/dispute/create/', {
            'session_id': str(self.session.id),
            'reason': 'Mentor dars sifatini kelishilgan darajada bajarmadi deb hisoblayman.',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Dispute.objects.filter(session=self.session, status='OPEN').exists())

    def test_cannot_create_dispute_for_unfinished_session(self):
        unfinished_session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='Unfinished session',
            scheduled_time=timezone.now() + timezone.timedelta(hours=1),
            status='CONFIRMED',
        )
        response = self.api.post('/api/v1/dispute/create/', {
            'session_id': str(unfinished_session.id),
            'reason': 'Bu sessiya hali tugamagan bo‘lsa ham nizo ochishga urinish.',
        }, format='json')
        self.assertEqual(response.status_code, 400)


class BarterSessionCompletionSafetyTest(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            email='student-complete-safety@skillswap.ai',
            password='TestPass123!',
        )
        self.mentor = User.objects.create_user(
            email='mentor-complete-safety@skillswap.ai',
            password='TestPass123!',
        )
        self.student.wallet.time_tokens = Decimal('0.00')
        self.student.wallet.save(update_fields=['time_tokens'])
        self.session = BarterSession.objects.create(
            student=self.student,
            mentor=self.mentor,
            topic='Rollback safety session',
            scheduled_time=timezone.now() - timezone.timedelta(hours=1),
            status='IN_PROGRESS',
            started_at=timezone.now() - timezone.timedelta(minutes=10),
        )

    def test_complete_session_does_not_persist_completed_state_on_token_failure(self):
        with self.assertRaises(ValidationError):
            BarterSessionService.complete_session(self.session, self.student)

        self.session.refresh_from_db()
        self.assertEqual(self.session.status, 'IN_PROGRESS')
        self.assertIsNone(self.session.ended_at)
