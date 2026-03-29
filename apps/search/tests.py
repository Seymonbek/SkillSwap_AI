from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.freelance.models import Job

User = get_user_model()


class UserSearchApiTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        User.objects.create_user(
            email='search-user@skillswap.ai',
            password='SearchPass123!',
            first_name='Search',
            last_name='User',
            bio='Backend Python expert',
        )

    def test_search_endpoint_hides_sensitive_fields(self):
        response = self.client.get('/api/v1/search/users/')

        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.data)
        self.assertNotIn('email', response.data['results'][0])
        self.assertNotIn('is_staff', response.data['results'][0])


class JobSearchApiTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            email='job-owner@skillswap.ai',
            password='JobOwnerPass123!',
            first_name='Job',
            last_name='Owner',
            is_kyc_verified=True,
        )
        Job.objects.create(
            client=self.owner,
            title='React dashboard',
            description='Need a modern dashboard UI',
            required_skills=['React', 'Tailwind'],
            status='OPEN',
        )

    def test_job_search_returns_frontend_fields(self):
        response = self.client.get('/api/v1/search/jobs/?search=dashboard')

        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['results'][0]['skills_required'], ['React', 'Tailwind'])
        self.assertEqual(response.data['results'][0]['owner']['first_name'], 'Job')
