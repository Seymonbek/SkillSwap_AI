from django.utils import timezone
from django.db import transaction
from rest_framework.exceptions import ValidationError

class BarterSessionService:

    @staticmethod
    def start_session(session, user):
        """Darsni boshlash"""
        if session.status != "SCHEDULED":
            raise ValidationError("Bu dars allaqachon boshlangan yoki yakunlangan.")

        # Faqat mentor yoki talaba boshlaydi
        if user not in [session.mentor, session.student]:
            raise ValidationError("Siz bu darsga kiritilmagansiz")

        session.status = "IN_PROGRESS"
        session.started_at = timezone.now()
        session.save()
        return session

    @staticmethod
    @transaction.atomic
    def complete_session(session, user):
        """Darsni tugatish va vaqtni tokenga aylantirish"""
        if session.status != "IN_PROGRESS":
            raise ValidationError("Dars jarayonda emas.")

        if user not in [session.mentor, session.student]:
            raise ValidationError("Ruxsat yo'q.")

        # Vaqtni hisoblaymiz
        session.ended_at = timezone.now()
        time_diff = session.ended_at - session.started_at
        minutes = int(time_diff.total_seconds() / 60)

        # Agar 1 daqiqadan kam bo'lsa, 1 deb olamiz
        if minutes < 1:
            minutes = 1

        # Token miqdorini belgilaymiz (1 daqiqa = 1 token)
        tokens_to_transfer = minutes

        session.duration_minutes = minutes
        session.earned_tokens = tokens_to_transfer
        session.status = "COMPLETED"
        session.save()


        # Tokenlarni o'tkazish
        if tokens_to_transfer > 0:
            # Deadlock oldini olish uchun hamyon ID larini tartiblaymiz
            wallet_ids = sorted([session.mentor.wallet.id, session.student.wallet.id])
            locked_wallets = session.mentor.wallet.__class__.objects.filter(id__in=wallet_ids).select_for_update()

            mentor_wallet = [w for w in locked_wallets if w.id == session.mentor.wallet.id][0]
            student_wallet = [w for w in locked_wallets if w.id == session.student.wallet.id][0]

            # Talabada yetarli token bormi? (Sotib oladi yoki o'zi dars o'tib ishlagan bo'ladi)
            if student_wallet.time_tokens < tokens_to_transfer:
                raise ValidationError(f"Talabada yetarli Time Token yo'q. Dars {minutes} daqiqa davom etdi, {tokens_to_transfer} token kerak.")

            student_wallet.time_tokens -= tokens_to_transfer
            mentor_wallet.time_tokens += tokens_to_transfer

            student_wallet.save()
            mentor_wallet.save()

        return session