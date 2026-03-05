from django.test import TestCase
from django.contrib.auth import get_user_model
from decimal import Decimal
from apps.users.models import Wallet
from apps.payments.services import PaymentService

User = get_user_model()


class TokenPurchaseTest(TestCase):
    """Time Token sotib olish testlari."""

    def setUp(self):
        self.user = User.objects.create_user(
            email='buyer@skillswap.ai',
            password='TestPass123!'
        )
        # Wallet yaratamiz (auto-create signal yo'q)
        self.wallet = Wallet.objects.create(
            user=self.user,
            usd_balance=Decimal('100.00'),
            time_tokens=Decimal('0'),
        )

    def test_buy_tokens_success(self):
        """Token sotib olish muvaffaqiyatli amalga oshishi kerak."""
        wallet = PaymentService.buy_time_tokens(
            user=self.user,
            token_amount=50,
            price_per_token=1.0
        )
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.time_tokens, Decimal('50'))
        self.assertEqual(self.wallet.usd_balance, Decimal('50.00'))

    def test_buy_tokens_insufficient_funds(self):
        """Mablag' yetarli bo'lmasa xato berishi kerak."""
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            PaymentService.buy_time_tokens(
                user=self.user,
                token_amount=200,
                price_per_token=1.0
            )

    def test_burn_tokens_success(self):
        """Token yoqish (burn) muvaffaqiyatli bo'lishi kerak."""
        self.wallet.time_tokens = Decimal('100')
        self.wallet.save()

        PaymentService.burn_tokens(
            user=self.user,
            amount=30,
            reason="Test burn"
        )
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.time_tokens, Decimal('70'))

    def test_burn_tokens_insufficient(self):
        """Token yetarli bo'lmasa burn xato berishi kerak."""
        from django.core.exceptions import ValidationError
        self.wallet.time_tokens = Decimal('5')
        self.wallet.save()

        with self.assertRaises(ValidationError):
            PaymentService.burn_tokens(
                user=self.user,
                amount=10,
                reason="Not enough"
            )
