"""
🔴 QIZIL OLAM — Reputation & Trust System
Cross-Reputation Bridge + Trust Score Calculator
"""
from decimal import Decimal
from django.db.models import Avg, Count
from apps.users.models import User, Review


class ReputationBridgeService:
    """
    Ko'k Olam (Barter) va Yashil Olam (Freelance) reytinglarini
    yagona Trust Score ga birlashtirish.
    """

    @staticmethod
    def calculate_trust_score(user) -> Decimal:
        """
        Trust Score formulasi (0 — 100):
        - Barter Rating   (max 25 ball) → barter_rating * 5
        - Freelance Rating (max 25 ball) → freelance_rating * 5
        - Review Count     (max 20 ball) → min(review_count, 20)
        - KYC Verified     (max 15 ball) → 15 agar tasdiqlangan
        - Streak Days      (max 15 ball) → min(streak_days, 15)
        """
        barter_score = min(float(user.barter_rating or 0) * 5, 25)
        freelance_score = min(float(user.freelance_rating or 0) * 5, 25)

        review_count = Review.objects.filter(receiver=user).count()
        review_score = min(review_count, 20)

        kyc_score = 15 if getattr(user, 'is_kyc_verified', False) else 0

        streak_score = min(user.streak_days or 0, 15)

        total = barter_score + freelance_score + review_score + kyc_score + streak_score
        return Decimal(str(round(min(total, 100), 2)))

    @staticmethod
    def bridge_reputation(user):
        """
        Ko'k Olam barter reytingini Yashil Olam ga o'tkazish.
        Barter da yaxshi ishlagan user Freelance da ham yaxshi boshlanadi.

        Formula: freelance_rating ning boshlang'ich bahosi = barter_rating * 0.6
        (Ya'ni barter da 5.0 bo'lsa, freelance da 3.0 dan boshlanadi)
        """
        if float(user.barter_rating or 0) > 0 and float(user.freelance_rating or 0) == 0:
            bridged_rating = float(user.barter_rating) * 0.6
            user.freelance_rating = Decimal(str(round(bridged_rating, 2)))
            user.save(update_fields=['freelance_rating'])

        return user

    @staticmethod
    def update_trust_score(user):
        """Trust Score ni hisoblaydi va bazaga saqlaydi."""
        user.trust_score = ReputationBridgeService.calculate_trust_score(user)
        user.save(update_fields=['trust_score'])
        return user
