from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.dispute.models import Dispute
from apps.dispute.services import DisputeResolutionService
from apps.freelance.models import Contract, Job
from apps.users.models import Wallet

User = get_user_model()


class DisputeFlowTest(TestCase):
    """Dispute create/resolve regression testlari."""

    def setUp(self):
        self.client_api = APIClient()
        self.admin_api = APIClient()
        self.client_user = User.objects.create_user(
            email='client-dispute@skillswap.ai',
            password='ClientPass123!',
        )
        self.freelancer = User.objects.create_user(
            email='freelancer-dispute@skillswap.ai',
            password='FreelancerPass123!',
        )
        self.admin = User.objects.create_superuser(
            email='admin-dispute@skillswap.ai',
            password='AdminPass123!',
        )
        self.client_wallet = self.client_user.wallet
        self.client_wallet.usd_balance = Decimal('50.00')
        self.client_wallet.frozen_usd = Decimal('100.00')
        self.client_wallet.save(update_fields=['usd_balance', 'frozen_usd'])
        self.freelancer_wallet = self.freelancer.wallet
        self.freelancer_wallet.usd_balance = Decimal('0.00')
        self.freelancer_wallet.save(update_fields=['usd_balance'])
        self.job = Job.objects.create(
            client=self.client_user,
            title='Dispute job',
            description='Need resolution test',
            budget=Decimal('100.00'),
            status='IN_PROGRESS',
        )
        self.contract = Contract.objects.create(
            job=self.job,
            client=self.client_user,
            freelancer=self.freelancer,
            total_amount=Decimal('100.00'),
            status='ACTIVE',
        )
        self.client_api.force_authenticate(self.client_user)
        self.admin_api.force_authenticate(self.admin)

    def test_create_dispute_blocks_duplicate_open_dispute(self):
        first_response = self.client_api.post('/api/v1/dispute/create/', {
            'contract_id': str(self.contract.id),
            'reason': 'Contract work has not been delivered properly yet.',
        }, format='json')
        second_response = self.client_api.post('/api/v1/dispute/create/', {
            'contract_id': str(self.contract.id),
            'reason': 'Trying to create the same dispute twice again.',
        }, format='json')

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 400)

    def test_split_resolution_updates_wallets_and_job(self):
        dispute = Dispute.objects.create(
            contract=self.contract,
            initiator=self.client_user,
            reason='Split this contract fairly between both parties.',
            status='OPEN',
        )

        DisputeResolutionService.resolve_dispute(
            dispute_id=dispute.id,
            resolution_type='SPLIT',
            refund_amount=Decimal('30.00'),
            release_amount=Decimal('70.00'),
        )

        self.client_wallet.refresh_from_db()
        self.freelancer_wallet.refresh_from_db()
        self.contract.refresh_from_db()
        self.job.refresh_from_db()
        dispute.refresh_from_db()

        self.assertEqual(self.client_wallet.frozen_usd, Decimal('0.00'))
        self.assertEqual(self.client_wallet.usd_balance, Decimal('80.00'))
        self.assertEqual(self.freelancer_wallet.usd_balance, Decimal('63.00'))
        self.assertEqual(self.contract.status, 'COMPLETED')
        self.assertEqual(self.job.status, 'COMPLETED')
        self.assertEqual(dispute.status, 'RESOLVED')
