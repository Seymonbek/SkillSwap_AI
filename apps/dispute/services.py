# apps/payments/services.py

from django.db import transaction
from django.core.exceptions import ValidationError
from decimal import Decimal

from apps.dispute.models import Dispute
# Modellarni chaqiramiz
from apps.users.models import User
from apps.freelance.models import Contract, Job
from apps.payments.models import PaymentTransaction

# Platforma komissiyasi (Masalan: 10%)
PLATFORM_FEE_PERCENT = Decimal('0.10')


class EscrowService:
    """
    Bu klass pulni xavfsiz muzlatish, yechish va qaytarish uchun javobgar.
    Hech qanday view yoki API to'g'ridan-to'g'ri Wallet modeliga tegmasligi kerak!
    Faqat shu Service orqali o'tishi shart.
    """

    @staticmethod
    @transaction.atomic
    def fund_contract(contract_id: int, client: User):
        """
        1. MIJOZ -> ESCROW (MUZLATISH)
        Ish boshlanishidan oldin pulni mijozdan olib, muzlatib qo'yamiz.
        """
        # 1. Shartnomani "qulflab" olamiz (boshqalar o'zgartira olmasligi uchun)
        contract = Contract.objects.select_for_update().get(id=contract_id)

        if contract.client != client:
            raise ValidationError("Siz bu shartnoma egasi emassiz!")

        if contract.status != 'PENDING':  # Yoki sening modelingda qanday bo'lsa (DRAFT/OPEN)
            raise ValidationError("Bu shartnoma allaqachon aktivlashgan yoki bekor qilingan.")

        # 2. Mijozning hamyonini "qulflab" tekshiramiz
        wallet = client.wallet  # select_for_update user modelida bo'lishi kerak yoki walletda
        # Agar Wallet alohida bo'lsa: Wallet.objects.select_for_update().get(user=client)

        total_amount = contract.total_amount

        if wallet.balance < total_amount:
            raise ValidationError(f"Hisobingizda mablag' yetarli emas. Kerak: ${total_amount}")

        # 3. PUL O'TKAZMASI (Real harakat)
        wallet.balance -= total_amount
        wallet.frozen_balance += total_amount  # Escrowga tushdi
        wallet.save()

        # 4. Statusni o'zgartiramiz
        contract.status = 'ACTIVE'
        contract.save()

        # 5. Tarixga yozamiz (Ledger)
        PaymentTransaction.objects.create(
            user=client,
            amount=total_amount,
            transaction_type='escrow_hold',
            status='success',
            related_contract=contract,
            description=f"Shartnoma #{contract.id} uchun mablag' muzlatildi."
        )

        return contract

    @staticmethod
    @transaction.atomic
    def release_payment(contract_id: int):
        """
        2. ESCROW -> FRILANSER (ISH BITDI)
        Mijoz ishni qabul qilganda ishlaydi.
        """
        contract = Contract.objects.select_for_update().get(id=contract_id)

        if contract.status != 'ACTIVE':
            raise ValidationError("Faqat aktiv shartnomalar to'lanishi mumkin.")

        client_wallet = contract.client.wallet
        freelancer_wallet = contract.freelancer.wallet

        amount = contract.total_amount

        # Komissiya hisoblash
        fee = amount * PLATFORM_FEE_PERCENT
        payout = amount - fee

        # 1. Mijozning muzlatilgan pulini kamaytiramiz
        client_wallet.frozen_balance -= amount
        client_wallet.save()

        # 2. Frilanserga toza pulni qo'shamiz
        freelancer_wallet.balance += payout
        freelancer_wallet.save()

        # 3. Platforma hisobiga foydani yozib qo'yish (Agar Admin Wallet bo'lsa)
        # admin_wallet.balance += fee ...

        # 4. Status update
        contract.status = 'COMPLETED'
        contract.save()

        # 5. Tarix (Frilanser uchun kirim)
        PaymentTransaction.objects.create(
            user=contract.freelancer,
            amount=payout,
            transaction_type='escrow_release',
            status='success',
            related_contract=contract,
            description=f"Shartnoma #{contract.id} bo'yicha to'lov (Komissiya: ${fee})"
        )

        return contract

    @staticmethod
    @transaction.atomic
    def refund_client(contract_id: int):
        """
        3. ESCROW -> MIJOZ (QAYTARISH)
        Agar ish bekor qilinsa yoki Nizo (Dispute) da mijoz yutsa.
        """
        contract = Contract.objects.select_for_update().get(id=contract_id)

        # Status tekshiruvi (Dispute yoki Active bo'lishi mumkin)
        if contract.status not in ['ACTIVE', 'IN_DISPUTE']:
            raise ValidationError("Bu shartnoma bo'yicha pul qaytarib bo'lmaydi.")

        client_wallet = contract.client.wallet
        amount = contract.total_amount

        # 1. Muzlatilgan pulni asosiy balansga qaytaramiz
        client_wallet.frozen_balance -= amount
        client_wallet.balance += amount
        client_wallet.save()

        # 2. Status update
        contract.status = 'CANCELLED'  # Yoki 'REFUNDED'
        contract.save()

        # 3. Tarix
        PaymentTransaction.objects.create(
            user=contract.client,
            amount=amount,
            transaction_type='escrow_refund',
            status='success',
            related_contract=contract,
            description=f"Shartnoma #{contract.id} bekor qilindi. Mablag' qaytarildi."
        )

        return contract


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

        :param dispute_id: Nizo ID raqami
        :param resolution_type: 'REFUND_CLIENT', 'RELEASE_FREELANCER', yoki 'SPLIT'
        :param refund_amount: Agar SPLIT bo'lsa, mijozga qancha?
        :param release_amount: Agar SPLIT bo'lsa, frilanserga qancha?
        """

        # 1. Nizoni va Shartnomani bloklab (lock) olamiz
        dispute = Dispute.objects.select_for_update().get(id=dispute_id)
        contract = dispute.contract  # Shartnoma ham avtomat olinadi

        if dispute.status != 'OPEN':
            raise ValidationError("Bu nizo allaqachon hal qilingan yoki yopilgan.")

        total_contract_value = contract.total_amount

        # --- 1-SCENARIO: MIJOZ YUTDI (100% QAYTARISH) ---
        if resolution_type == 'REFUND_CLIENT':
            # Bizdagi tayyor Escrow servisni ishlatamiz (kodni qayta yozmaslik uchun)
            EscrowService.refund_client(contract.id)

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
            # Validatsiya: pullar yig'indisi shartnoma summasiga tengmi?
            if not refund_amount or not release_amount:
                raise ValidationError("Split qilish uchun summalar ko'rsatilishi shart.")

            if (Decimal(refund_amount) + Decimal(release_amount)) != total_contract_value:
                raise ValidationError(f"Summalar noto'g'ri! Jami: ${total_contract_value} bo'lishi kerak.")

            client_wallet = contract.client.wallet
            freelancer_wallet = contract.freelancer.wallet

            # A) Mijozdan pulni yechish (muzlatilgan joydan)
            client_wallet.frozen_balance -= total_contract_value

            # B) Mijozga o'z ulushini qaytarish
            client_wallet.balance += Decimal(refund_amount)
            client_wallet.save()

            # C) Frilanserga o'z ulushini berish (Komissiya ayirib tashlanadi)
            gross_payout = Decimal(release_amount)
            fee = gross_payout * PLATFORM_FEE_PERCENT
            net_payout = gross_payout - fee

            freelancer_wallet.balance += net_payout
            freelancer_wallet.save()

            # D) Statuslarni yangilash
            contract.status = 'COMPLETED'  # Baribir ish yopildi hisoblanadi
            contract.save()

            dispute.resolution = 'SPLIT'
            dispute.refund_amount = refund_amount
            dispute.release_amount = release_amount

            # E) Tarixga yozish (Audit)
            # Mijozga qaytgan qism
            PaymentTransaction.objects.create(
                user=contract.client,
                amount=refund_amount,
                transaction_type='escrow_refund',
                status='success',
                related_contract=contract,
                description=f"Nizo bo'yicha qisman qaytarildi (Split)"
            )

            # Frilanserga tushgan qism
            PaymentTransaction.objects.create(
                user=contract.freelancer,
                amount=net_payout,
                transaction_type='escrow_release',
                status='success',
                related_contract=contract,
                description=f"Nizo bo'yicha qisman to'landi (Split). Komissiya: ${fee}"
            )

        else:
            raise ValidationError("Noto'g'ri qaror turi tanlandi.")

        # Yakuniy status yangilash
        dispute.status = 'RESOLVED'
        dispute.save()

        return dispute