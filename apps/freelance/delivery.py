"""
📦 DELIVERY SERVICE — Ishni topshirish va qabul qilish mantiqlari.
Frilanser → Submit → Mijoz → Approve / Revision / Dispute
"""
from django.db import transaction
from django.core.exceptions import ValidationError

from .models import Contract, WorkSubmission
from apps.notifications.services import NotificationService


class DeliveryService:
    """Ishni topshirish va qabul qilish xizmati."""

    @staticmethod
    @transaction.atomic
    def submit_work(contract, freelancer, file=None, link='', comment=''):
        """
        Frilanser ishni topshiradi.
        1. Validatsiya: Faqat shartnoma freelanceri topshira oladi
        2. WorkSubmission yaratadi
        3. Contract statusini PENDING_APPROVAL ga o'tkazadi
        4. Mijozga xabar yuboradi
        """
        # Xavfsizlik: faqat shu shartnomaning frilanseri topshira oladi
        if contract.freelancer != freelancer:
            raise ValidationError("Siz bu shartnomaning frilanseri emassiz.")

        if contract.status not in ('ACTIVE', 'PENDING_APPROVAL'):
            raise ValidationError(f"Bu shartnomaning holati '{contract.status}'. Faqat faol shartnomaga ish topshirish mumkin.")

        # Agar fayl ham link ham bo'lmasa — xato
        if not file and not link:
            raise ValidationError("Kamida bitta fayl yoki havola yuborish shart.")

        # Revision raqamini hisoblash (nechahchi marta topshiryapti)
        existing_count = WorkSubmission.objects.filter(contract=contract).count()

        submission = WorkSubmission(
            contract=contract,
            freelancer=freelancer,
            file=file,
            link=link,
            comment=comment,
            status='SUBMITTED',
            revision_number=existing_count + 1,
        )
        submission.full_clean()  # Fayl hajmini tekshiradi (clean() metodini chaqiradi)
        submission.save()

        # Contract statusini yangilash
        contract.status = 'PENDING_APPROVAL'
        contract.save(update_fields=['status'])

        # Mijozga xabar yuborish
        try:
            NotificationService.send_notification(
                user=contract.client,
                title="📦 Yangi ish topshirildi!",
                message=f"Frilanser {freelancer.email} ishni topshirdi. "
                        f"Tekshirib, qabul qiling yoki qayta ishlashni so'rang.",
                notification_type='info'
            )
        except Exception:
            pass  # Xabar yuborishda xato bo'lsa ham, submission saqlanadi

        return submission

    @staticmethod
    @transaction.atomic
    def approve_submission(submission, client):
        """
        Mijoz ishni qabul qiladi.
        1. Validatsiya: Faqat shartnoma mijozi qabul qila oladi
        2. Submission statusini APPROVED ga o'tkazadi
        3. Contract statusini COMPLETED ga o'tkazadi
        4. Escrow pulni frilanserga bo'shatadi
        5. Frilanserga xabar yuboradi
        """
        contract = submission.contract

        if contract.client != client:
            raise ValidationError("Siz bu shartnomaning mijozi emassiz.")

        if submission.status != 'SUBMITTED':
            raise ValidationError(f"Bu topshiriq allaqachon '{submission.get_status_display()}' holatida.")

        # Statuslarni yangilash
        submission.status = 'APPROVED'
        submission.save(update_fields=['status'])

        contract.status = 'COMPLETED'
        contract.save(update_fields=['status'])

        # Escrow pulni bo'shatish
        try:
            from apps.payments.services import EscrowService
            EscrowService.release_payment(contract.id)
        except Exception:
            pass  # Agar Escrow xatosi bo'lsa ham, status o'zgaradi

        # Frilanserga xabar yuborish
        try:
            NotificationService.send_notification(
                user=contract.freelancer,
                title="🎉 Ishingiz qabul qilindi!",
                message=f"Mijoz {client.email} ishingizni qabul qildi. Pul hisobingizga tushdi.",
                notification_type='success'
            )
        except Exception:
            pass

        return submission

    @staticmethod
    @transaction.atomic
    def request_revision(submission, client, feedback=''):
        """
        Mijoz qayta ishlashni so'raydi.
        1. Validatsiya: Faqat shartnoma mijozi so'ray oladi
        2. Submission statusini REVISION_REQUESTED ga o'tkazadi
        3. Mijoz izohini saqlaydi
        4. Contract statusini ACTIVE ga qaytaradi
        5. Frilanserga xabar yuboradi
        """
        contract = submission.contract

        if contract.client != client:
            raise ValidationError("Siz bu shartnomaning mijozi emassiz.")

        if submission.status != 'SUBMITTED':
            raise ValidationError(f"Bu topshiriq allaqachon '{submission.get_status_display()}' holatida.")

        submission.status = 'REVISION_REQUESTED'
        submission.client_feedback = feedback
        submission.save(update_fields=['status', 'client_feedback'])

        # Contract statusini ACTIVE ga qaytarish
        contract.status = 'ACTIVE'
        contract.save(update_fields=['status'])

        # Frilanserga xabar yuborish
        try:
            NotificationService.send_notification(
                user=contract.freelancer,
                title="🔄 Qayta ishlash so'raldi",
                message=f"Mijoz izoh qoldirdi: \"{feedback[:100]}...\" "
                        f"Iltimos, ishni qayta ko'rib chiqing.",
                notification_type='warning'
            )
        except Exception:
            pass

        return submission
