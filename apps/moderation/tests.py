from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.barter.models import BarterSession
from apps.common.models import AuditLog
from apps.moderation.reputation import ReputationBridgeService
from apps.moderation.services import FraudDetectionService

User = get_user_model()


class TrustScoreTest(TestCase):
    """Trust Score hisoblash testlari."""

    def setUp(self):
        self.user = User.objects.create_user(
            email='trust@skillswap.ai',
            password='TestPass123!'
        )

    def test_new_user_trust_score_is_low(self):
        """Yangi foydalanuvchining Trust Score'i past bo'lishi kerak."""
        score = ReputationBridgeService.calculate_trust_score(self.user)
        self.assertLessEqual(score, 20)

    def test_kyc_verified_increases_trust(self):
        """KYC tasdiqlangan user'ning Trust Score'i yuqoriroq."""
        self.user.is_kyc_verified = True
        self.user.save()

        score = ReputationBridgeService.calculate_trust_score(self.user)
        self.assertGreaterEqual(score, 15)

    def test_trust_score_max_is_100(self):
        """Trust Score 100 dan oshmasligi kerak."""
        score = ReputationBridgeService.calculate_trust_score(self.user)
        self.assertLessEqual(score, 100)


class FraudDetectionTest(TestCase):
    """Firibgarlikni aniqlash testlari."""

    def setUp(self):
        self.user = User.objects.create_user(
            email='fraud@skillswap.ai',
            password='TestPass123!'
        )
        self.other_user = User.objects.create_user(
            email='fraud-peer@skillswap.ai',
            password='TestPass123!'
        )

    def test_clean_user_no_alerts(self):
        """Oddiy foydalanuvchida hech qanday ogohlantirish bo'lmasligi kerak."""
        alerts = FraudDetectionService.detect_suspicious_activity(self.user)
        self.assertEqual(len(alerts), 0)

    def test_detect_suspicious_returns_list(self):
        """Natija list ko'rinishida qaytishi kerak."""
        alerts = FraudDetectionService.detect_suspicious_activity(self.user)
        self.assertIsInstance(alerts, list)

    def test_check_collusion_flags_shared_ip_without_verified_context(self):
        AuditLog.objects.create(actor=self.user, action='LOGIN', ip_address='10.10.10.10')
        AuditLog.objects.create(actor=self.other_user, action='LOGIN', ip_address='10.10.10.10')

        is_fraud, reason = FraudDetectionService.check_collusion(self.user, self.other_user)

        self.assertTrue(is_fraud)
        self.assertIn('bitta IP', reason)

    def test_check_collusion_allows_completed_barter_session_review_with_shared_ip(self):
        AuditLog.objects.create(actor=self.user, action='LOGIN', ip_address='10.10.10.10')
        AuditLog.objects.create(actor=self.other_user, action='LOGIN', ip_address='10.10.10.10')
        session = BarterSession.objects.create(
            student=self.user,
            mentor=self.other_user,
            topic='Fraud-safe barter review',
            scheduled_time=timezone.now() - timezone.timedelta(hours=1),
            status='COMPLETED',
            started_at=timezone.now() - timezone.timedelta(hours=2),
            ended_at=timezone.now() - timezone.timedelta(hours=1, minutes=30),
        )

        is_fraud, reason = FraudDetectionService.check_collusion(
            self.user,
            self.other_user,
            session=session,
        )

        self.assertFalse(is_fraud)
        self.assertIsNone(reason)
