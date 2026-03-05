from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.users.models import Wallet

User = get_user_model()


class UserRegistrationTest(TestCase):
    """Foydalanuvchi ro'yxatdan o'tish testlari."""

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
