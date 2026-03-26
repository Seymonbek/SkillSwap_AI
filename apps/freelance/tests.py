from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.freelance.models import Job, Proposal, Contract

User = get_user_model()


class ProposalAcceptFlowTest(TestCase):
    """Taklif qabul qilish oqimi regression testlari."""

    def setUp(self):
        self.client_api = APIClient()
        self.client_user = User.objects.create_user(
            email='client@skillswap.ai',
            password='ClientPass123!',
        )
        self.freelancer = User.objects.create_user(
            email='freelancer@skillswap.ai',
            password='FreelancerPass123!',
        )
        self.other_freelancer = User.objects.create_user(
            email='other@skillswap.ai',
            password='OtherPass123!',
        )
        self.job = Job.objects.create(
            client=self.client_user,
            title='API integration',
            description='Need backend integration work',
            budget=Decimal('250.00'),
            status='OPEN',
        )
        self.accepted_proposal = Proposal.objects.create(
            freelancer=self.freelancer,
            job=self.job,
            cover_letter='I can do this project.',
            proposed_price=Decimal('220.00'),
        )
        self.rejected_proposal = Proposal.objects.create(
            freelancer=self.other_freelancer,
            job=self.job,
            cover_letter='Alternative proposal.',
            proposed_price=Decimal('210.00'),
        )
        self.client_api.force_authenticate(self.client_user)

    def test_accept_proposal_creates_contract_and_rejects_others(self):
        response = self.client_api.post(
            f'/api/v1/freelance/proposals/{self.accepted_proposal.id}/accept/'
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Contract.objects.filter(
                job=self.job,
                client=self.client_user,
                freelancer=self.freelancer,
                total_amount=Decimal('220.00'),
                status='ACTIVE',
            ).exists()
        )

        self.job.refresh_from_db()
        self.accepted_proposal.refresh_from_db()
        self.rejected_proposal.refresh_from_db()

        self.assertEqual(self.job.status, 'IN_PROGRESS')
        self.assertEqual(self.accepted_proposal.status, 'ACCEPTED')
        self.assertEqual(self.rejected_proposal.status, 'REJECTED')
