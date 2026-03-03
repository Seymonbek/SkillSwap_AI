from django.db import transaction
from django.core.exceptions import ValidationError
from django.conf import settings
from rest_framework.exceptions import APIException
import stripe

from apps.users.models import User, Wallet
from .models import PaymentTransaction

stripe.api_key = settings.STRIPE_SECRET_KEY  # Settingsdan to'g'ri kalitni olamiz


class PaymentGatewayError(APIException):
    status_code = 400
    default_detail = "To'lov tizimida xatolik yuz berdi."


class PaymentService:

    @staticmethod
    @transaction.atomic
    def buy_time_tokens(user: User, token_amount: int, price_per_token: float):
        """
        Foydalanuvchi USD balansidan pul yechib, Time Token sotib oladi.
        """
        total_cost = token_amount * price_per_token

        # User hamyonini qulflab olamiz (Double spend himoyasi)
        try:
            wallet = Wallet.objects.select_for_update().get(user=user)
        except Wallet.DoesNotExist:
            raise ValidationError("Hamyon topilmadi.")

        # Pul yetarli ekanligini tekshiramiz
        if wallet.usd_balance < total_cost:
            raise ValidationError(f"Mablag' yetarli emas. Sizga {total_cost}$ kerak.")

        # 1. Pulni yechamiz
        wallet.usd_balance -= total_cost

        # 2. Token qo'shamiz (FIXED: oldin usd_balancega qo'shilayotgandi)
        wallet.time_tokens += token_amount
        wallet.save()

        # Tarixga yozamiz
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
    def create_stripe_payment_intent(user: User, amount_usd: float, description: str):
        """
        Stripe'da to'lov sessiyasini yaratadi.
        """
        try:
            # Stripe cents (tiyin) bilan ishlaydi
            amount_cents = int(float(amount_usd) * 100)

            # Stripe intent yaratish
            intent = stripe.PaymentIntent.create(
                amount=amount_cents,
                currency='usd',
                metadata={'user_id': user.id},  # Webhook orqali userni tanish uchun
                description=description
            )

            # Bazaga "Kutilmoqda" (Pending) deb yozib qo'yamiz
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

            # Frontendga client_secret qaytaramiz
            return intent['client_secret']

        except Exception as e:
            raise PaymentGatewayError(f"Stripe Error: {str(e)}")

    @staticmethod
    @transaction.atomic
    def confirm_payment(provider_transaction_id: str):
        """
        WEBHOOK UCHUN:
        Stripe bizga "Pul yechildi" degan xabar yuborganda ishlaydi.
        """
        # 1. Tranzaksiyani topamiz
        transaction_obj = PaymentTransaction.objects.select_for_update().filter(
            provider_transaction_id=provider_transaction_id
        ).first()

        # Agar tranzaksiya topilmasa yoki allaqachon to'langan bo'lsa
        if not transaction_obj or transaction_obj.status == 'success':
            return None

            # 2. Statusni o'zgartiramiz
        transaction_obj.status = 'success'
        transaction_obj.save()

        # 3. Userning balansini to'ldiramiz
        try:
            wallet = Wallet.objects.select_for_update().get(user=transaction_obj.user)
            wallet.usd_balance += transaction_obj.amount
            wallet.save()
        except Wallet.DoesNotExist:
            # Juda kam uchraydigan holat, lekin logga yozib qo'yish kerak
            pass

        return transaction_obj