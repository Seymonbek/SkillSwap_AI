from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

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
