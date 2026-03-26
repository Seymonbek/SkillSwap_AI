from django.db import transaction
from django.core.exceptions import ValidationError
from decimal import Decimal

from apps.dispute.models import Dispute
from apps.freelance.models import Contract
from apps.payments.models import PaymentTransaction
from apps.payments.services import EscrowService  # Markaziy Escrow Servisni import qilamiz
from apps.users.models import Wallet

# Platforma komissiyasi (Masalan: 10%)
PLATFORM_FEE_PERCENT = Decimal('0.10')


class DisputeResolutionService:
    """
    Bu xizmat Admin qarorini moliyaviy ijro etish uchun javobgar.
    Bu yerda xato qilishga haqqimiz yo'q!
    """

    @staticmethod
    @transaction.atomic
    def resolve_dispute(dispute_id: int, resolution_type: str, refund_amount=None, release_amount=None):
        """
        Admin hukmini ijro etish funksiyasi.
        """

        # 1. Nizoni va Shartnomani bloklab (lock) olamiz
        dispute = Dispute.objects.select_for_update().get(id=dispute_id)
        
        if dispute.status != 'OPEN':
            raise ValidationError("Bu nizo allaqachon hal qilingan yoki yopilgan.")

        # 🔥 AGAR BARTER (TOKEN) NIZOSI BO'LSA
        if dispute.session:
            return DisputeResolutionService._resolve_token_dispute(dispute, resolution_type)

        # 🔥 AGAR FREELANCE (PUL) NIZOSI BO'LSA
        contract = dispute.contract
        total_contract_value = contract.total_amount
        client_wallet = Wallet.objects.select_for_update().get(user=contract.client)
        if client_wallet.frozen_usd < total_contract_value:
            raise ValidationError("Nizoni hal qilish uchun escrow hisobida yetarli muzlatilgan mablag' topilmadi.")

        # --- 1-SCENARIO: MIJOZ YUTDI (100% QAYTARISH) ---
        if resolution_type == 'REFUND_CLIENT':
            # Bizdagi tayyor Escrow servisni ishlatamiz (kodni qayta yozmaslik uchun)
            EscrowService.refund_payment(contract.id)

            dispute.resolution = 'REFUND_CLIENT'
            dispute.refund_amount = total_contract_value
            dispute.release_amount = 0

        # --- 2-SCENARIO: FRILANSER YUTDI (100% TO'LASH) ---
        elif resolution_type == 'RELEASE_FREELANCER':
            # Tayyor servis
            EscrowService.release_payment(contract.id)

            dispute.resolution = 'RELEASE_FREELANCER'
            dispute.release_amount = total_contract_value
            dispute.refund_amount = 0

        # --- 3-SCENARIO: MUROSA / BO'LISH (SPLIT) - ENG QIYINI 🔥 ---
        elif resolution_type == 'SPLIT':
            # Validatsiya
            if refund_amount is None or release_amount is None:
                raise ValidationError("Split qilish uchun summalar ko'rsatilishi shart.")

            refund_amount = Decimal(refund_amount)
            release_amount = Decimal(release_amount)

            if (refund_amount + release_amount) != total_contract_value:
                raise ValidationError(f"Summalar noto'g'ri! Jami: ${total_contract_value} bo'lishi kerak.")

            freelancer_wallet = contract.freelancer.wallet

            # Hamyonlarni qulflab olamiz
            wallets = client_wallet.__class__.objects.filter(
                id__in=[client_wallet.id, freelancer_wallet.id]
            ).select_for_update()
            
            client_wallet = wallets.get(id=client_wallet.id)
            freelancer_wallet = wallets.get(id=freelancer_wallet.id)


            # A) Mijozdan pulni yechish (muzlatilgan joydan)
            client_wallet.frozen_usd -= total_contract_value

            # B) Mijozga o'z ulushini qaytarish
            if refund_amount > 0:
                client_wallet.usd_balance += refund_amount
                PaymentTransaction.objects.create(
                    user=contract.client,
                    amount=refund_amount,
                    transaction_type='escrow_refund',
                    status='success',
                    related_contract=contract,
                    description=f"Nizo bo'yicha qisman qaytarildi (Split)"
                )

            client_wallet.save()

            # C) Frilanserga o'z ulushini berish (Komissiya ayirib tashlanadi)
            if release_amount > 0:
                fee = release_amount * PLATFORM_FEE_PERCENT
                net_payout = release_amount - fee

                freelancer_wallet.usd_balance += net_payout
                PaymentTransaction.objects.create(
                    user=contract.freelancer,
                    amount=net_payout,
                    transaction_type='escrow_release',
                    status='success',
                    related_contract=contract,
                    description=f"Nizo bo'yicha qisman to'landi (Split). Komissiya: ${fee}"
                )
            
            freelancer_wallet.save()

            # D) Statuslarni yangilash
            contract.status = 'COMPLETED'
            contract.save()
            if contract.job.status != 'COMPLETED':
                contract.job.status = 'COMPLETED'
                contract.job.save(update_fields=['status'])

            dispute.resolution = 'SPLIT'
            dispute.refund_amount = refund_amount
            dispute.release_amount = release_amount

        else:
            raise ValidationError("Noto'g'ri qaror turi tanlandi.")

        # Yakuniy status yangilash
        dispute.status = 'RESOLVED'
        dispute.save()

        return dispute

    @staticmethod
    def _resolve_token_dispute(dispute, resolution_type):
        """
        Token nizosini hal qilish.
        Bu yerda pul emas, Tokenlar qaytariladi.
        """
        session = dispute.session
        token_amount = Decimal(session.earned_tokens or session.token_cost or 0)

        student_wallet = Wallet.objects.select_for_update().get(user=session.student)
        mentor_wallet = Wallet.objects.select_for_update().get(user=session.mentor)

        if resolution_type == 'REFUND_CLIENT': # Talabaga qaytarish
            # Mentordan yechib, talabaga qaytarish
            if mentor_wallet.time_tokens >= token_amount:
                mentor_wallet.time_tokens -= token_amount
                student_wallet.time_tokens += token_amount
                
                mentor_wallet.save()
                student_wallet.save()
                
                dispute.resolution = 'REFUND_CLIENT'
            else:
                raise ValidationError("Mentorda yetarli token yo'q (Qaytarib bo'lmaydi).")

        elif resolution_type == 'RELEASE_FREELANCER': # Mentor haqli
            # Hech narsa o'zgarmaydi, tokenlar allaqachon mentorda
            dispute.resolution = 'RELEASE_FREELANCER'
            
        else:
            raise ValidationError("Token nizosida faqat to'liq qaytarish yoki qoldirish mumkin.")

        dispute.status = 'RESOLVED'
        dispute.save()
        return dispute
