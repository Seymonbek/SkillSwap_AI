from django.utils import timezone
from django.db import transaction
from rest_framework.exceptions import ValidationError
from decimal import Decimal

class BarterSessionService:
    @staticmethod
    def _get_locked_session(session_id):
        return (
            __import__('apps.barter.models', fromlist=['BarterSession'])
            .BarterSession.objects.select_for_update()
            .select_related('mentor', 'student')
            .get(id=session_id)
        )

    @staticmethod
    @transaction.atomic
    def confirm_session(session, user):
        """Mentor sessiyani tasdiqlaydi."""
        session = BarterSessionService._get_locked_session(session.id)
        if session.status not in ["PENDING", "SCHEDULED"]:
            raise ValidationError("Faqat kutilayotgan sessiyani tasdiqlash mumkin.")
        if user != session.mentor:
            raise ValidationError("Sessiyani faqat mentor tasdiqlay oladi.")
        if session.scheduled_time <= timezone.now():
            raise ValidationError("Vaqti o'tgan sessiyani tasdiqlab bo'lmaydi.")

        session.status = "CONFIRMED"
        session.save(update_fields=["status"])
        return session

    @staticmethod
    @transaction.atomic
    def cancel_session(session, user):
        """Mentor yoki student darsni boshlanishidan oldin bekor qiladi."""
        session = BarterSessionService._get_locked_session(session.id)
        if session.status in ["COMPLETED", "CANCELLED"]:
            raise ValidationError("Bu sessiyani endi bekor qilib bo'lmaydi.")
        if user not in [session.mentor, session.student]:
            raise ValidationError("Ruxsat yo'q.")
        if session.status == "IN_PROGRESS":
            raise ValidationError("Boshlangan darsni bekor qilib bo'lmaydi, uni yakunlash yoki nizo ochish kerak.")

        session.status = "CANCELLED"
        session.save(update_fields=["status"])
        return session

    @staticmethod
    @transaction.atomic
    def start_session(session, user):
        """Darsni boshlash"""
        session = BarterSessionService._get_locked_session(session.id)
        if session.status not in ["SCHEDULED", "CONFIRMED"]:
            raise ValidationError("Bu dars allaqachon boshlangan yoki yakunlangan.")

        # Faqat mentor yoki talaba boshlaydi
        if user not in [session.mentor, session.student]:
            raise ValidationError("Siz bu darsga kiritilmagansiz")

        if session.scheduled_time > timezone.now() + timezone.timedelta(minutes=15):
            raise ValidationError("Darsni juda erta boshlab bo'lmaydi.")

        session.status = "IN_PROGRESS"
        session.started_at = timezone.now()
        session.save(update_fields=["status", "started_at"])
        return session

    @staticmethod
    @transaction.atomic
    def complete_session(session, user):
        """Darsni tugatish va vaqtni tokenga aylantirish"""
        session = BarterSessionService._get_locked_session(session.id)
        if session.status != "IN_PROGRESS":
            raise ValidationError("Dars jarayonda emas.")

        if user not in [session.mentor, session.student]:
            raise ValidationError("Ruxsat yo'q.")
        if session.started_at is None:
            raise ValidationError("Dars boshlanmagan, yakunlab bo'lmaydi.")

        # Vaqtni hisoblaymiz
        session.ended_at = timezone.now()
        time_diff = session.ended_at - session.started_at
        minutes = int(time_diff.total_seconds() / 60)

        # Agar 1 daqiqadan kam bo'lsa, 1 deb olamiz
        if minutes < 1:
            minutes = 1
        if minutes > 180:
            raise ValidationError("Dars davomiyligi ruxsat etilgan maksimumdan oshib ketgan. Admin bilan bog'laning.")

        # Token miqdorini belgilaymiz (1 daqiqa = 1 token)
        tokens_to_transfer = minutes

        # Tokenlarni o'tkazishdan oldin balansni tekshiramiz
        if tokens_to_transfer > 0:
            wallet_ids = sorted([session.mentor.wallet.id, session.student.wallet.id])
            locked_wallets = list(
                session.mentor.wallet.__class__.objects.filter(id__in=wallet_ids).select_for_update()
            )

            mentor_wallet = next(w for w in locked_wallets if w.id == session.mentor.wallet.id)
            student_wallet = next(w for w in locked_wallets if w.id == session.student.wallet.id)

            if student_wallet.time_tokens < Decimal(tokens_to_transfer):
                raise ValidationError(
                    f"Talabada yetarli Time Token yo'q. Dars {minutes} daqiqa davom etdi, {tokens_to_transfer} token kerak."
                )

        session.duration_minutes = minutes
        session.earned_tokens = tokens_to_transfer
        session.token_cost = Decimal(tokens_to_transfer)
        session.status = "COMPLETED"
        session.save(update_fields=["duration_minutes", "earned_tokens", "token_cost", "status", "ended_at"])


        # Tokenlarni o'tkazish
        if tokens_to_transfer > 0:
            student_wallet.time_tokens -= tokens_to_transfer
            mentor_wallet.time_tokens += tokens_to_transfer

            student_wallet.save()
            mentor_wallet.save()

        return session
