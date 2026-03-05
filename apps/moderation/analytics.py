"""
🛡 ADMIN ANALYTICS SERVICE
Platforma moliyaviy hisobotlari va statistikasi.
"""
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, Count, Avg, Q, F
from apps.payments.models import PaymentTransaction
from apps.users.models import User, Wallet, Review
from apps.freelance.models import Contract
from apps.barter.models import BarterSession
from apps.dispute.models import Dispute


class AnalyticsService:
    """Platform darajasidagi statistika va moliyaviy hisobotlar."""

    @staticmethod
    def get_daily_revenue(days: int = 30) -> dict:
        """Kunlik tushumlar (so'nggi N kun)."""
        since = timezone.now() - timedelta(days=days)
        transactions = PaymentTransaction.objects.filter(
            created_at__gte=since,
            status='COMPLETED'
        )

        total_deposits = transactions.filter(
            transaction_type='DEPOSIT'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        total_commissions = transactions.filter(
            transaction_type='COMMISSION'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        total_token_purchases = transactions.filter(
            transaction_type='TOKEN_PURCHASE'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        return {
            'period_days': days,
            'total_deposits': float(total_deposits),
            'total_commissions': float(total_commissions),
            'total_token_purchases': float(total_token_purchases),
            'net_revenue': float(total_commissions),
        }

    @staticmethod
    def get_token_circulation() -> dict:
        """Token aylanmasi statistikasi."""
        wallets = Wallet.objects.aggregate(
            total_tokens=Sum('time_tokens'),
            total_usd=Sum('usd_balance'),
            total_frozen=Sum('frozen_usd'),
        )

        token_burns = PaymentTransaction.objects.filter(
            transaction_type='TOKEN_BURN', status='COMPLETED'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        token_purchases = PaymentTransaction.objects.filter(
            transaction_type='TOKEN_PURCHASE', status='COMPLETED'
        ).count()

        return {
            'total_tokens_in_circulation': wallets['total_tokens'] or 0,
            'total_usd_in_wallets': float(wallets['total_usd'] or 0),
            'total_frozen_usd': float(wallets['total_frozen'] or 0),
            'total_tokens_burned': float(token_burns),
            'total_token_purchases': token_purchases,
        }

    @staticmethod
    def get_platform_stats() -> dict:
        """Umumiy platforma statistikasi."""
        return {
            'total_users': User.objects.count(),
            'active_users_30d': User.objects.filter(
                last_activity__gte=timezone.now() - timedelta(days=30)
            ).count(),
            'kyc_verified_users': User.objects.filter(is_kyc_verified=True).count(),

            'total_contracts': Contract.objects.count(),
            'active_contracts': Contract.objects.filter(status='ACTIVE').count(),
            'completed_contracts': Contract.objects.filter(status='COMPLETED').count(),

            'total_barter_sessions': BarterSession.objects.count(),
            'completed_barter_sessions': BarterSession.objects.filter(status='COMPLETED').count(),

            'total_disputes': Dispute.objects.count(),
            'open_disputes': Dispute.objects.filter(status='OPEN').count(),
            'resolved_disputes': Dispute.objects.filter(status='RESOLVED').count(),

            'avg_barter_rating': float(
                User.objects.aggregate(avg=Avg('barter_rating'))['avg'] or 0
            ),
            'avg_freelance_rating': float(
                User.objects.aggregate(avg=Avg('freelance_rating'))['avg'] or 0
            ),
        }
