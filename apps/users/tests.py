import base64
import shutil
import tempfile
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django.test.utils import override_settings
from rest_framework.test import APIClient
import pyotp
from django.core.cache import cache
from apps.users.models import Wallet, Review
from apps.users.signals import CACHE_VERSION_KEY
from apps.common.models import AuditLog
from apps.barter.models import BarterSession
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class UserRegistrationTest(TestCase):
    """Foydalanuvchi ro'yxatdan o'tish testlari."""

    def setUp(self):
        self.client = APIClient()

    def test_create_user_with_email(self):
        """Email bilan oddiy foydalanuvchi yaratish."""
        user = User.objects.create_user(
            email='test@skillswap.ai',
            password='TestPass123!',
            first_name='Test',
            last_name='User'
        )
        self.assertEqual(user.email, 'test@skillswap.ai')
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_create_superuser(self):
        """Superuser yaratish."""
        admin = User.objects.create_superuser(
            email='admin@skillswap.ai',
            password='AdminPass123!'
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_user_without_email_raises_error(self):
        """Email bo'lmasa xato berishi kerak."""
        with self.assertRaises(ValueError):
            User.objects.create_user(email='', password='TestPass123!')

    def test_djoser_registration_endpoint_is_public(self):
        response = self.client.post('/api/v1/auth/users/', {
            'email': 'new-user@skillswap.ai',
            'first_name': 'New',
            'last_name': 'User',
            'password': 'StrongPass123!',
            're_password': 'StrongPass123!',
        }, format='json')

        self.assertIn(response.status_code, [201, 204])


class UserProfileTest(TestCase):
    """Profil va Trust Score testlari."""

    def setUp(self):
        self.user = User.objects.create_user(
            email='profile@skillswap.ai',
            password='TestPass123!',
            first_name='Ali',
            last_name='Karimov'
        )

    def test_trust_score_default_is_zero(self):
        """Yangi foydalanuvchining Trust Score'i 0 bo'lishi kerak."""
        self.assertEqual(self.user.trust_score, 0)

    def test_user_str_with_full_name(self):
        """Ism-familiya bo'lsa str da ikkalasi ham bo'lishi kerak."""
        result = str(self.user)
        self.assertIn('Ali', result)
        self.assertIn('profile@skillswap.ai', result)

    def test_user_str_without_name(self):
        """Ismi bo'lmasa faqat email qaytishi kerak."""
        user = User.objects.create_user(
            email='noname@skillswap.ai',
            password='TestPass123!'
        )
        self.assertEqual(str(user), 'noname@skillswap.ai')


class JWTLoginFlowTest(TestCase):
    """JWT login va 2FA oqimi testlari."""

    def setUp(self):
        self.client = APIClient()
        self.password = 'TestPass123!'
        self.user = User.objects.create_user(
            email='login@skillswap.ai',
            password=self.password,
        )

    def test_login_without_2fa_returns_tokens(self):
        response = self.client.post('/api/v1/auth/jwt/create/', {
            'email': self.user.email,
            'password': self.password,
        }, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['requires_2fa'])
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_with_2fa_returns_challenge(self):
        secret = pyotp.random_base32()
        self.user.is_two_factor_enabled = True
        self.user.two_factor_secret = secret
        self.user.save(update_fields=['is_two_factor_enabled', 'two_factor_secret'])

        response = self.client.post('/api/v1/auth/jwt/create/', {
            'email': self.user.email,
            'password': self.password,
        }, format='json')

        self.assertEqual(response.status_code, 202)
        self.assertTrue(response.data['requires_2fa'])
        self.assertIn('temp_token', response.data)

    def test_verify_2fa_returns_tokens(self):
        secret = pyotp.random_base32()
        self.user.is_two_factor_enabled = True
        self.user.two_factor_secret = secret
        self.user.save(update_fields=['is_two_factor_enabled', 'two_factor_secret'])

        login_response = self.client.post('/api/v1/auth/jwt/create/', {
            'email': self.user.email,
            'password': self.password,
        }, format='json')

        code = pyotp.TOTP(secret).now()
        verify_response = self.client.post('/api/v1/auth/jwt/2fa/verify/', {
            'temp_token': login_response.data['temp_token'],
            'code': code,
        }, format='json')

        self.assertEqual(verify_response.status_code, 200)
        self.assertIn('access', verify_response.data)
        self.assertIn('refresh', verify_response.data)


class PublicUserSearchTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='public-search@skillswap.ai',
            password='PublicPass123!',
            first_name='Public',
            last_name='User',
            bio='Python mentor',
        )

    def test_public_search_hides_sensitive_fields(self):
        response = self.client.get('/api/v1/users/search/')

        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.data)
        self.assertNotIn('email', response.data['results'][0])
        self.assertNotIn('is_staff', response.data['results'][0])
        self.assertIn('date_joined', response.data['results'][0])

    def test_user_save_bumps_search_cache_version(self):
        initial_version = cache.get(CACHE_VERSION_KEY, 1)
        self.user.first_name = 'Updated'
        self.user.save(update_fields=['first_name'])
        bumped_version = cache.get(CACHE_VERSION_KEY)

        self.assertEqual(bumped_version, initial_version + 1)


class LogoutFlowTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='logout@skillswap.ai',
            password='LogoutPass123!',
        )
        self.client.force_authenticate(self.user)

    def test_logout_blacklists_refresh_and_writes_audit_log(self):
        refresh = RefreshToken.for_user(self.user)
        response = self.client.post('/api/v1/auth/logout/', {
            'refresh': str(refresh),
        }, format='json')

        self.assertEqual(response.status_code, 204)
        self.assertTrue(
            AuditLog.objects.filter(
                actor=self.user,
                action='LOGOUT',
                target_model='User',
                target_id=str(self.user.id),
            ).exists()
        )


class ReviewApiFlowTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.reviewer = User.objects.create_user(
            email='reviewer@skillswap.ai',
            password='ReviewPass123!',
        )
        self.receiver = User.objects.create_user(
            email='receiver@skillswap.ai',
            password='ReviewPass123!',
        )
        self.client.force_authenticate(self.reviewer)

    def test_completed_barter_session_review_is_allowed_even_with_shared_ip_history(self):
        AuditLog.objects.create(actor=self.reviewer, action='LOGIN', ip_address='172.16.1.1')
        AuditLog.objects.create(actor=self.receiver, action='LOGIN', ip_address='172.16.1.1')
        session = BarterSession.objects.create(
            student=self.reviewer,
            mentor=self.receiver,
            topic='Completed barter review context',
            scheduled_time=timezone.now() - timezone.timedelta(hours=1),
            status='COMPLETED',
            started_at=timezone.now() - timezone.timedelta(hours=2),
            ended_at=timezone.now() - timezone.timedelta(hours=1, minutes=15),
        )

        response = self.client.post('/api/v1/users/reviews/', {
            'receiver': self.receiver.id,
            'review_type': 'BARTER',
            'rating': 5,
            'comment': 'Halol barter darsi',
            'session': str(session.id),
        }, format='json')

        self.assertEqual(response.status_code, 201)

    def test_review_list_supports_receiver_filter(self):
        other_receiver = User.objects.create_user(
            email='other-receiver@skillswap.ai',
            password='ReviewPass123!',
        )
        Review.objects.create(
            reviewer=self.reviewer,
            receiver=self.receiver,
            review_type='BARTER',
            rating=5,
            comment='Kerakli sharh',
        )
        Review.objects.create(
            reviewer=self.reviewer,
            receiver=other_receiver,
            review_type='FREELANCE',
            rating=3,
            comment='Boshqa sharh',
        )

        self.client.force_authenticate(user=None)
        response = self.client.get(f'/api/v1/users/reviews/?receiver={self.receiver.id}')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['receiver'], self.receiver.id)


class TwoFactorApiTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='2fa@skillswap.ai',
            password='TwoFactorPass123!',
        )
        self.client.force_authenticate(self.user)

    def test_setup_response_contains_frontend_friendly_fields(self):
        response = self.client.post('/api/v1/users/2fa/enable_2fa_setup/', {}, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertIn('qr_code', response.data)
        self.assertIn('qr_code_url', response.data)
        self.assertIn('secret', response.data)
        self.assertTrue(response.data['qr_code'].startswith('otpauth://'))


class MediaServingTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.temp_media_root = tempfile.mkdtemp(prefix='skillswap-media-test-')

    def tearDown(self):
        shutil.rmtree(self.temp_media_root, ignore_errors=True)

    @override_settings(USE_S3=False)
    def test_uploaded_avatar_is_served_from_media_url(self):
        png_bytes = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wn0K1sAAAAASUVORK5CYII='
        )
        avatar = SimpleUploadedFile('avatar.png', png_bytes, content_type='image/png')

        with override_settings(MEDIA_ROOT=self.temp_media_root):
            user = User.objects.create_user(
                email='avatar-media@skillswap.ai',
                password='AvatarPass123!',
                avatar=avatar,
            )

            response = self.client.get(user.avatar.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), png_bytes)
