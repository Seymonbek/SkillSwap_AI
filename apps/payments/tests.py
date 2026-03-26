from django.test import TestCase
from django.contrib.auth import get_user_model
from decimal import Decimal
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient
from apps.users.models import Wallet
from apps.payments.services import PaymentService, EscrowService
from apps.freelance.models import Job, Contract
from apps.payments.models import PayoutRequest

User = get_user_model()


class TokenPurchaseTest(TestCase):
    """Time Token sotib olish testlari."""

    def setUp(self):
        self.user = User.objects.create_user(
            email='buyer@skillswap.ai',
            password='TestPass123!'
        )
        self.wallet = self.user.wallet
        self.wallet.usd_balance = Decimal('100.00')
        self.wallet.time_tokens = Decimal('0')
        self.wallet.save(update_fields=['usd_balance', 'time_tokens'])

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
        self.wallet.time_tokens = Decimal('5')
        self.wallet.save()

        with self.assertRaises(ValidationError):
            PaymentService.burn_tokens(
                user=self.user,
                amount=10,
                reason="Not enough"
            )


class EscrowContractFlowTest(TestCase):
    """Contract release/refund oqimi testlari."""

    def setUp(self):
        self.client_user = User.objects.create_user(
            email='client-pay@skillswap.ai',
            password='ClientPass123!'
        )
        self.freelancer = User.objects.create_user(
            email='freelancer-pay@skillswap.ai',
            password='FreelancerPass123!'
        )
        self.client_wallet = self.client_user.wallet
        self.client_wallet.usd_balance = Decimal('500.00')
        self.client_wallet.frozen_usd = Decimal('100.00')
        self.client_wallet.save(update_fields=['usd_balance', 'frozen_usd'])
        self.freelancer_wallet = self.freelancer.wallet
        self.freelancer_wallet.usd_balance = Decimal('0.00')
        self.freelancer_wallet.save(update_fields=['usd_balance'])
        self.job = Job.objects.create(
            client=self.client_user,
            title='Backend fixes',
            description='Need backend work',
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

    def test_release_payment_marks_contract_and_job_completed(self):
        EscrowService.release_payment(self.contract.id, approved_by=self.client_user)

        self.client_wallet.refresh_from_db()
        self.freelancer_wallet.refresh_from_db()
        self.contract.refresh_from_db()
        self.job.refresh_from_db()

        self.assertEqual(self.client_wallet.frozen_usd, Decimal('0.00'))
        self.assertEqual(self.freelancer_wallet.usd_balance, Decimal('90.00'))
        self.assertEqual(self.contract.status, 'COMPLETED')
        self.assertEqual(self.job.status, 'COMPLETED')

    def test_release_payment_rejects_double_processing(self):
        EscrowService.release_payment(self.contract.id, approved_by=self.client_user)
        with self.assertRaises(ValidationError):
            EscrowService.release_payment(self.contract.id, approved_by=self.client_user)

    def test_refund_payment_marks_contract_and_job_cancelled(self):
        EscrowService.refund_payment(self.contract.id)

        self.client_wallet.refresh_from_db()
        self.contract.refresh_from_db()
        self.job.refresh_from_db()

        self.assertEqual(self.client_wallet.usd_balance, Decimal('600.00'))
        self.assertEqual(self.client_wallet.frozen_usd, Decimal('0.00'))
        self.assertEqual(self.contract.status, 'CANCELLED')
        self.assertEqual(self.job.status, 'CANCELLED')

    def test_fund_contract_moves_balance_to_escrow(self):
        self.client_wallet.usd_balance = Decimal('300.00')
        self.client_wallet.frozen_usd = Decimal('0.00')
        self.client_wallet.save(update_fields=['usd_balance', 'frozen_usd'])

        EscrowService.fund_contract(self.contract.id, self.client_user)

        self.client_wallet.refresh_from_db()
        self.contract.refresh_from_db()
        self.job.refresh_from_db()

        self.assertEqual(self.client_wallet.usd_balance, Decimal('200.00'))
        self.assertEqual(self.client_wallet.frozen_usd, Decimal('100.00'))
        self.assertEqual(self.contract.status, 'ACTIVE')
        self.assertEqual(self.job.status, 'IN_PROGRESS')


class PayoutRequestFlowTest(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.user = User.objects.create_user(
            email='payout@skillswap.ai',
            password='PayoutPass123!'
        )
        self.wallet = self.user.wallet
        self.wallet.usd_balance = Decimal('250.00')
        self.wallet.save(update_fields=['usd_balance'])
        self.client_api.force_authenticate(self.user)

    def test_create_payout_request_reserves_balance(self):
        response = self.client_api.post('/api/v1/payments/payouts/', {
            'amount': '100.00',
            'method': 'BANK_TRANSFER',
            'details': {'iban': 'DE1234567890'}
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.usd_balance, Decimal('150.00'))
        self.assertTrue(PayoutRequest.objects.filter(user=self.user, amount=Decimal('100.00'), status='PENDING').exists())
