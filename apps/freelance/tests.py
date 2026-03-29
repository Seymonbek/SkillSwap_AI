from decimal import Decimal
from unittest.mock import patch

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


class JobApiContractTest(TestCase):
    """Jobs endpointlari frontend bilan mos kontrakt qaytarishini tekshiradi."""

    def setUp(self):
        self.client_api = APIClient()
        self.owner = User.objects.create_user(
            email='owner@skillswap.ai',
            password='OwnerPass123!',
            first_name='Ali',
            last_name='Owner',
            location='Tashkent',
            freelance_rating=Decimal('4.80'),
            is_kyc_verified=True,
        )
        self.other_user = User.objects.create_user(
            email='other-user@skillswap.ai',
            password='OtherUserPass123!',
        )
        self.open_job = Job.objects.create(
            client=self.owner,
            title='Frontend dashboard',
            description='Need a polished dashboard page',
            budget=Decimal('400.00'),
            status='OPEN',
            required_skills=['React', 'Tailwind'],
        )
        self.completed_job = Job.objects.create(
            client=self.owner,
            title='Legacy cleanup',
            description='Refactor old code paths',
            budget=Decimal('150.00'),
            status='COMPLETED',
            required_skills=['Python'],
        )
        Proposal.objects.create(
            freelancer=self.other_user,
            job=self.open_job,
            cover_letter='I can finish this quickly.',
            proposed_price=Decimal('390.00'),
        )

    def test_manual_job_create_defaults_to_open(self):
        self.client_api.force_authenticate(self.owner)

        response = self.client_api.post(
            '/api/v1/freelance/jobs/',
            {
                'title': 'Manual posting',
                'description': 'Need a manual job posting created from the UI.',
                'budget': '500.00',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'OPEN')
        created_job = Job.objects.get(id=response.data['id'])
        self.assertEqual(created_job.status, 'OPEN')

    def test_job_list_supports_status_filter_and_returns_frontend_friendly_fields(self):
        self.client_api.force_authenticate(self.owner)

        response = self.client_api.get('/api/v1/freelance/jobs/?status=OPEN')

        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['count'], 1)

        payload = response.data['results'][0]
        self.assertEqual(payload['id'], str(self.open_job.id))
        self.assertEqual(str(payload['budget_min']), '400.00')
        self.assertEqual(str(payload['budget_max']), '400.00')
        self.assertEqual(payload['proposals_count'], 1)
        self.assertEqual(payload['skills_required'], ['React', 'Tailwind'])
        self.assertEqual(payload['owner']['id'], self.owner.id)
        self.assertTrue(payload['owner']['is_verified'])

    def test_non_owner_cannot_patch_job(self):
        self.client_api.force_authenticate(self.other_user)

        response = self.client_api.patch(
            f'/api/v1/freelance/jobs/{self.open_job.id}/',
            {'title': 'Hacked title'},
            format='json',
        )

        self.assertEqual(response.status_code, 403)


class ProposalListFilteringTest(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.client_user = User.objects.create_user(
            email='proposal-owner@skillswap.ai',
            password='ProposalOwnerPass123!',
        )
        self.freelancer = User.objects.create_user(
            email='proposal-freelancer@skillswap.ai',
            password='ProposalFreelancerPass123!',
            first_name='Frel',
            last_name='Anser',
        )
        self.first_job = Job.objects.create(
            client=self.client_user,
            title='First job',
            description='First job description',
            budget=Decimal('120.00'),
            status='OPEN',
        )
        self.second_job = Job.objects.create(
            client=self.client_user,
            title='Second job',
            description='Second job description',
            budget=Decimal('220.00'),
            status='OPEN',
        )
        Proposal.objects.create(
            freelancer=self.freelancer,
            job=self.first_job,
            cover_letter='First job proposal.',
            proposed_price=Decimal('100.00'),
        )
        Proposal.objects.create(
            freelancer=self.freelancer,
            job=self.second_job,
            cover_letter='Second job proposal.',
            proposed_price=Decimal('200.00'),
        )
        self.client_api.force_authenticate(self.client_user)

    def test_proposal_list_filters_by_job(self):
        response = self.client_api.get(f'/api/v1/freelance/proposals/?job={self.first_job.id}')

        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(str(response.data['results'][0]['job']), str(self.first_job.id))
        self.assertEqual(response.data['results'][0]['freelancer_detail']['first_name'], 'Frel')


class AIGenerateEndpointsTest(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.user = User.objects.create_user(
            email='ai-user@skillswap.ai',
            password='AiUserPass123!',
        )
        self.client_api.force_authenticate(self.user)

    @patch('apps.freelance.views.JobCreationService.create_draft_job_from_ai')
    def test_generate_and_save_returns_flat_and_nested_payload(self, mock_create_draft_job):
        draft_job = Job.objects.create(
            client=self.user,
            title='AI draft',
            description='AI generated description',
            required_skills=['Django', 'API'],
            suggested_milestones=[{'title': 'Discovery'}],
            status='DRAFT',
        )
        mock_create_draft_job.return_value = draft_job

        response = self.client_api.post(
            '/api/v1/freelance/ai/generate-and-save/',
            {'prompt': 'Build me a backend-heavy Django API project'},
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(str(response.data['job_id']), str(draft_job.id))
        self.assertEqual(response.data['title'], 'AI draft')
        self.assertEqual(response.data['data']['required_skills'], ['Django', 'API'])

    @patch('apps.freelance.views.AIScopeGeneratorService.generate_scope')
    def test_generate_scope_accepts_job_id(self, mock_generate_scope):
        job = Job.objects.create(
            client=self.user,
            title='Scope source job',
            description='Existing job description used as context',
            required_skills=['React'],
            status='OPEN',
        )
        mock_generate_scope.return_value = {
            'title': 'Scoped project',
            'description': 'Detailed scope text',
            'required_skills': ['React', 'API'],
            'milestones': [{'title': 'Plan'}],
        }

        response = self.client_api.post(
            '/api/v1/freelance/ai/generate-scope/',
            {'job_id': str(job.id)},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['success'])
        self.assertEqual(response.data['scope'], 'Detailed scope text')
        self.assertEqual(response.data['analysis']['title'], 'Scoped project')
