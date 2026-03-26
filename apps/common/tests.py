from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.common.models import AuditLog
from apps.users.models import KYC

User = get_user_model()


class HealthcheckViewTest(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_liveness_endpoint(self):
        response = self.client.get('/api/v1/common/health/live/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'ok')

    def test_readiness_endpoint(self):
        response = self.client.get('/api/v1/common/health/ready/')
        self.assertIn(response.status_code, [200, 503])
        self.assertIn('checks', response.data)

    def test_request_id_is_exposed_in_response_headers(self):
        response = self.client.get('/api/v1/common/health/live/', HTTP_X_REQUEST_ID='req-test-123')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Request-ID'], 'req-test-123')


class MetricsViewTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            email='metrics-admin@skillswap.ai',
            password='AdminPass123!'
        )

    def test_metrics_endpoint_requires_admin(self):
        response = self.client.get('/api/v1/common/metrics/')
        self.assertIn(response.status_code, [401, 403])

    def test_metrics_endpoint_returns_operational_counts(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get('/api/v1/common/metrics/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'ok')
        self.assertIn('users_total', response.data['metrics'])


class ModerationAuditLogTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            email='admin-audit@skillswap.ai',
            password='AdminPass123!'
        )
        self.user = User.objects.create_user(
            email='audit-user@skillswap.ai',
            password='UserPass123!'
        )
        self.kyc = KYC.objects.create(
            user=self.user,
            document_photo='kyc/documents/test.jpg',
            selfie_photo='kyc/selfies/test.jpg',
            status='PENDING',
        )
        self.client.force_authenticate(self.admin)

    def test_kyc_review_creates_audit_log(self):
        response = self.client.post(
            f'/api/v1/moderation/kyc/{self.kyc.id}/review/',
            {'action': 'APPROVE'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            AuditLog.objects.filter(
                actor=self.admin,
                target_model='KYC',
                target_id=str(self.kyc.id),
                details__event='kyc_approved',
            ).exists()
        )

    def test_request_id_is_persisted_in_audit_log(self):
        response = self.client.post(
            f'/api/v1/moderation/kyc/{self.kyc.id}/review/',
            {'action': 'APPROVE'},
            format='json',
            HTTP_X_REQUEST_ID='audit-req-1',
        )

        self.assertEqual(response.status_code, 200)
        audit_entry = AuditLog.objects.filter(
            actor=self.admin,
            target_model='KYC',
            target_id=str(self.kyc.id),
        ).first()
        self.assertIsNotNone(audit_entry)
        self.assertEqual(audit_entry.details.get('request_id'), 'audit-req-1')
