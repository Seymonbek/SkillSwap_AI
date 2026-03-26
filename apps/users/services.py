import pyotp
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.core import signing
import json

class TwoFactorService:
    """
    Google Authenticator (TOTP) xizmati.
    """

    @staticmethod
    def generate_secret():
        """Yangi maxfiy kalit yaratadi (32 belgili)"""
        return pyotp.random_base32()

    @staticmethod
    def get_provisioning_uri(user, secret):
        """QR kod uchun havola yaratadi"""
        return pyotp.totp.TOTP(secret).provisioning_uri(
            name=user.email,
            issuer_name="SkillSwap AI"
        )

    @staticmethod
    def verify_code(secret, code):
        """Kiritilgan kodni tekshiradi"""
        if not secret:
            return False
        totp = pyotp.totp.TOTP(secret)
        return totp.verify(code)

    @staticmethod
    def generate_login_challenge(user):
        """2FA login oqimi uchun qisqa muddatli challenge token yaratadi."""
        return signing.dumps({"user_id": str(user.id)}, salt="users.2fa.login")

    @staticmethod
    def resolve_login_challenge(token, max_age=300):
        """Challenge tokenni tekshiradi va ichidagi user identifikatorini qaytaradi."""
        payload = signing.loads(token, salt="users.2fa.login", max_age=max_age)
        return payload["user_id"]


class UserDataService:
    """
    🔥 YANGI: GDPR Data Export.
    Foydalanuvchining barcha ma'lumotlarini yig'ib beradi.
    """
    @staticmethod
    def export_user_data(user):
        data = {
            "profile": {
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "bio": user.bio,
                "date_joined": user.date_joined,
            },
            "wallet": {
                "usd_balance": str(user.wallet.usd_balance),
                "time_tokens": str(user.wallet.time_tokens),
            },
            "jobs": list(user.client_jobs.values('title', 'status', 'created_at')),
            "contracts": list(user.freelancer_contracts.values('total_amount', 'status', 'created_at')),
            "reviews_given": list(user.given_reviews.values('rating', 'comment', 'created_at')),
            "reviews_received": list(user.received_reviews.values('rating', 'comment', 'created_at')),
        }
        return json.dumps(data, cls=DjangoJSONEncoder, indent=4)
