from django.db import transaction
from django.core.exceptions import ValidationError
from django.conf import settings
from rest_framework.exceptions import APIException
from decimal import Decimal
import stripe

from apps.users.models import User, Wallet
from apps.freelance.models import Contract, Milestone
from .models import PaymentTransaction, PayoutRequest
from apps.common.models import PlatformSettings # 🔥 YANGI: Sozlamalar
from apps.notifications.services import NotificationService

stripe.api_key = settings.STRIPE_SECRET_KEY


def _normalize_percent(value):
    return Decimal(str(value)) / Decimal('100')

class PaymentGatewayError(APIException):
    status_code = 400
    default_detail = "To'lov tizimida xatolik yuz berdi."


class EscrowService:
    """
    Kafil (Escrow) xizmat mantiqlari.
    """

    @staticmethod
    @transaction.atomic
    def fund_contract(contract_id, client):
        """Butun shartnoma summasini escrow'ga muzlatish."""
        contract = Contract.objects.select_for_update().select_related('job', 'client').get(id=contract_id)
        if contract.client != client:
            raise ValidationError("Siz faqat o'zingizning shartnomangizni moliyalashtira olasiz.")
        if contract.status == 'COMPLETED':
            raise ValidationError("Yakunlangan shartnomani qayta moliyalashtirib bo'lmaydi.")
        if contract.status == 'CANCELLED':
            raise ValidationError("Bekor qilingan shartnomani moliyalashtirib bo'lmaydi.")

        wallet = Wallet.objects.select_for_update().get(user=client)
        if wallet.usd_balance < contract.total_amount:
            raise ValidationError("Hamyoningizda shartnomani moliyalashtirish uchun yetarli mablag' yo'q.")

        wallet.usd_balance -= contract.total_amount
        wallet.frozen_usd += contract.total_amount
        wallet.save()

        contract.status = 'ACTIVE'
        contract.save(update_fields=['status'])
        if contract.job.status != 'IN_PROGRESS':
            contract.job.status = 'IN_PROGRESS'
            contract.job.save(update_fields=['status'])

        PaymentTransaction.objects.create(
            user=client,
            amount=contract.total_amount,
            transaction_type='escrow_hold',
            status='success',
            related_contract=contract,
            description=f"Shartnoma #{contract.id} uchun mablag' escrow'ga muzlatildi."
        )

        return contract

    @staticmethod
    @transaction.atomic
    def fund_milestone(milestone, client):
        """Mijoz bosqichni pul bilan ta'minlaydi (Pul Escrowga muzlatiladi)"""
        if milestone.status != "PENDING":
            raise ValidationError("Bu bosqich allaqachon muzlatilgan yoki to'langan.")
        if milestone.contract.client != client:
            raise ValidationError("Siz faqat o'z loyihangizni moliyalashtira olasiz.")

        wallet = Wallet.objects.select_for_update().get(user=client)

        if wallet.usd_balance < milestone.amount:
            raise ValidationError("Hamyoningizda yetarli mablag' yo'q, Iltimos. hisobni to'ldiring")

        wallet.usd_balance -= milestone.amount
        wallet.frozen_usd += milestone.amount
        wallet.save()

        milestone.status = "FUNDED"
        milestone.save()
        
        PaymentTransaction.objects.create(
            user=client,
            amount=milestone.amount,
            transaction_type='escrow_hold',
            status='success',
            related_contract=milestone.contract,
            description=f"Bosqich '{milestone.title}' uchun mablag' muzlatildi."
        )

        return milestone


    @staticmethod
    @transaction.atomic
    def release_milestone(milestone, client):
        """Ish bitgach, Mijoz pulni Frilanserga bo'shatib beradi"""
        if milestone.status != "FUNDED":
            raise ValidationError("Pul hali muzlatilmagan yoki allaqachon to'lab bo'lingan")
        if milestone.contract.client != client:
            raise ValidationError("Sizda bunga ruxsat yo'q")

        contract = milestone.contract
        freelancer = contract.freelancer

        wallet_ids = sorted([client.wallet.id, freelancer.wallet.id])
        locked_wallets = Wallet.objects.filter(id__in=wallet_ids).select_for_update()
        client_wallet = next(w for w in locked_wallets if w.id == client.wallet.id)
        freelancer_wallet = next(w for w in locked_wallets if w.id == freelancer.wallet.id)

        # 🔥 DINAMIK KOMISSIYA + PRO TEKSHIRUVI
        platform_settings = PlatformSettings.load()
        
        # PRO obunachi borligini tekshiramiz (subscriptions app dan)
        is_pro = freelancer.subscriptions.filter(is_active=True).exists()
        
        commission_percent = platform_settings.freelance_commission_pro if is_pro else platform_settings.freelance_commission_default
        
        fee = milestone.amount * _normalize_percent(commission_percent)
        payout = milestone.amount - fee

        client_wallet.frozen_usd -= milestone.amount
        freelancer_wallet.usd_balance += payout

        client_wallet.save()
        freelancer_wallet.save()

        milestone.status = "COMPLETED"
        milestone.save()
        
        PaymentTransaction.objects.create(
            user=freelancer,
            amount=payout,
            transaction_type='escrow_release',
            status='success',
            related_contract=contract,
            description=f"Bosqich '{milestone.title}' uchun to'lov (Komissiya: {commission_percent}% = ${fee})"
        )

        if not contract.milestones.exclude(status='COMPLETED').exists():
            contract.status = 'COMPLETED'
            contract.save()
            contract.job.status = 'COMPLETED'
            contract.job.save()

        return milestone

    @staticmethod
    @transaction.atomic
    def refund_payment(contract_id: int):
        contract = Contract.objects.select_for_update().get(id=contract_id)
        client_wallet = Wallet.objects.select_for_update().get(user=contract.client)
        
        amount = contract.total_amount
        if contract.status == 'CANCELLED':
            raise ValidationError("Bu shartnoma allaqachon bekor qilingan.")
        if client_wallet.frozen_usd < amount:
            raise ValidationError("Qaytarish uchun escrow hisobida yetarli mablag' topilmadi.")
        
        client_wallet.frozen_usd -= amount
        client_wallet.usd_balance += amount
        client_wallet.save()

        contract.status = 'CANCELLED'
        contract.save()
        if contract.job.status != 'CANCELLED':
            contract.job.status = 'CANCELLED'
            contract.job.save(update_fields=['status'])

        PaymentTransaction.objects.create(
            user=contract.client,
            amount=amount,
            transaction_type='escrow_refund',
            status='success',
            related_contract=contract,
            description=f"Shartnoma #{contract.id} bekor qilindi. Mablag' qaytarildi."
        )

        return contract
        
    @staticmethod
    @transaction.atomic
    def release_payment(contract_id: int, approved_by=None):
        contract = Contract.objects.select_for_update().get(id=contract_id)
        if approved_by is not None and contract.client != approved_by:
            raise ValidationError("Siz faqat o'zingizning shartnomangiz bo'yicha to'lovni tasdiqlay olasiz.")
        if contract.status == 'COMPLETED':
            raise ValidationError("Bu shartnoma bo'yicha to'lov allaqachon yakunlangan.")
        if contract.status == 'CANCELLED':
            raise ValidationError("Bekor qilingan shartnoma bo'yicha to'lovni chiqarib bo'lmaydi.")

        client_wallet = Wallet.objects.select_for_update().get(user=contract.client)
        freelancer_wallet = Wallet.objects.select_for_update().get(user=contract.freelancer)

        amount = contract.total_amount
        if client_wallet.frozen_usd < amount:
            raise ValidationError("Escrow hisobida yetarli muzlatilgan mablag' topilmadi.")
        
        # 🔥 DINAMIK KOMISSIYA
        settings = PlatformSettings.load()
        commission_percent = settings.freelance_commission_default # Dispute holatida default olamiz
        
        fee = amount * _normalize_percent(commission_percent)
        payout = amount - fee

        client_wallet.frozen_usd -= amount
        client_wallet.save()

        freelancer_wallet.usd_balance += payout
        freelancer_wallet.save()

        contract.status = 'COMPLETED'
        contract.save()
        if contract.job.status != 'COMPLETED':
            contract.job.status = 'COMPLETED'
            contract.job.save(update_fields=['status'])

        PaymentTransaction.objects.create(
            user=contract.freelancer,
            amount=payout,
            transaction_type='escrow_release',
            status='success',
            related_contract=contract,
            description=f"Shartnoma #{contract.id} bo'yicha to'lov (Komissiya: ${fee})"
        )

        return contract


class PaymentService:

    @staticmethod
    @transaction.atomic
    def buy_time_tokens(user: User, token_amount: int, price_per_token: float):
        total_cost = Decimal(token_amount) * Decimal(price_per_token)
        try:
            wallet = Wallet.objects.select_for_update().get(user=user)
        except Wallet.DoesNotExist:
            raise ValidationError("Hamyon topilmadi.")

        if wallet.usd_balance < total_cost:
            raise ValidationError(f"Mablag' yetarli emas. Sizga {total_cost}$ kerak.")

        wallet.usd_balance -= total_cost
        wallet.time_tokens += Decimal(token_amount)
        wallet.save()

        PaymentTransaction.objects.create(
            user=user,
            amount=total_cost,
            currency='USD',
            transaction_type='buy_tokens',
            status='success',
            description=f"{token_amount} ta Time Token sotib olindi."
        )

        return wallet

    @staticmethod
    @transaction.atomic
    def burn_tokens(user: User, amount: int, reason: str):
        amount = Decimal(amount)
        wallet = Wallet.objects.select_for_update().get(user=user)

        if wallet.time_tokens < amount:
            raise ValidationError("Tokenlar yetarli emas.")

        wallet.time_tokens -= amount
        wallet.save()
        return wallet

    @staticmethod
    def create_stripe_payment_intent(user: User, amount_usd: float, description: str):
        try:
            amount_cents = int(float(amount_usd) * 100)
            intent = stripe.PaymentIntent.create(
                amount=amount_cents,
                currency='usd',
                metadata={'user_id': user.id},
                description=description
            )
            PaymentTransaction.objects.create(
                user=user,
                amount=amount_usd,
                currency='USD',
                transaction_type='deposit',
                status='pending',
                provider_transaction_id=intent['id'],
                payment_method='stripe',
                description=description
            )
            return intent['client_secret']

        except Exception as e:
            raise PaymentGatewayError(f"Stripe Error: {str(e)}")

    @staticmethod
    @transaction.atomic
    def confirm_payment(provider_transaction_id: str):
        transaction_obj = PaymentTransaction.objects.select_for_update().filter(
            provider_transaction_id=provider_transaction_id
        ).first()

        if not transaction_obj or transaction_obj.status == 'success':
            return None

        transaction_obj.status = 'success'
        transaction_obj.save()

        try:
            wallet = Wallet.objects.select_for_update().get(user=transaction_obj.user)
            wallet.usd_balance += transaction_obj.amount
            wallet.save()
        except Wallet.DoesNotExist:
            pass

        return transaction_obj

    @staticmethod
    @transaction.atomic
    def create_payout_request(user: User, amount, method: str, details: dict):
        amount = Decimal(str(amount))
        wallet = Wallet.objects.select_for_update().get(user=user)

        if wallet.usd_balance < amount:
            raise ValidationError("Payout so'rovi uchun balans yetarli emas.")

        wallet.usd_balance -= amount
        wallet.save()

        payout = PayoutRequest.objects.create(
            user=user,
            amount=amount,
            method=method,
            details=details,
            status='PENDING',
        )

        NotificationService.send_notification(
            user=user,
            title="Payout so'rovi yaratildi",
            message=f"${amount} miqdoridagi payout so'rovingiz qabul qilindi.",
            notification_type='PAYMENT',
            action_url='/wallet/payouts',
            entity_type='payout_request',
            entity_id=payout.id,
        )

        return payout
