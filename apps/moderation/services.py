from django.db.models import Count
from django.utils import timezone
from datetime import timedelta
from apps.common.models import AuditLog
from apps.users.models import Review
from apps.freelance.models import Contract


class FraudDetectionService:
    """
    Firibgarlik va soxta reytinglarni aniqlash xizmati.
    "Kuzatuvchi Ko'z" (The Watcher)
    """

    @staticmethod
    def _has_verified_review_context(user1, user2, session=None, contract=None):
        participant_ids = {user1.id, user2.id}

        if session is not None:
            session_participants = {session.mentor_id, session.student_id}
            if session.status == 'COMPLETED' and session_participants == participant_ids:
                return True

        if contract is not None:
            contract_participants = {contract.client_id, contract.freelancer_id}
            if contract.status == 'COMPLETED' and contract_participants == participant_ids:
                return True

        return False

    @staticmethod
    def check_collusion(user1, user2, *, session=None, contract=None):
        """
        Ikki foydalanuvchi o'rtasida til biriktirish (Collusion) borligini tekshiradi.
        """
        has_verified_context = FraudDetectionService._has_verified_review_context(
            user1,
            user2,
            session=session,
            contract=contract,
        )

        # 1. IP Manzil tekshiruvi (AuditLog dan)
        user1_ips = AuditLog.objects.filter(actor=user1).values_list('ip_address', flat=True).distinct()
        user2_ips = AuditLog.objects.filter(actor=user2).values_list('ip_address', flat=True).distinct()

        common_ips = {ip for ip in (set(user1_ips) & set(user2_ips)) if ip}
        if common_ips and not has_verified_context:
            return True, f"Foydalanuvchilar bitta IP dan kirgan: {common_ips}"

        # 2. O'zaro reytinglar soni
        reviews_1_to_2 = Review.objects.filter(reviewer=user1, receiver=user2).count()
        reviews_2_to_1 = Review.objects.filter(reviewer=user2, receiver=user1).count()
        
        if reviews_1_to_2 > 2 and reviews_2_to_1 > 2:
             return True, "Foydalanuvchilar bir-biriga juda ko'p reyting qo'ygan (Aylana reyting)."

        return False, None

    @staticmethod
    def detect_suspicious_activity(user):
        """
        Foydalanuvchining shubhali harakatlarini aniqlaydi.
        Returns: list[dict] — aniqlangan shubhali holatlar ro'yxati
        """
        alerts = []
        now = timezone.now()
        one_hour_ago = now - timedelta(hours=1)
        one_day_ago = now - timedelta(days=1)

        # 1. 1 soat ichida 5+ ta shartnoma tuzish (Bot yoki firibgar)
        recent_contracts = Contract.objects.filter(
            client=user,
            created_at__gte=one_hour_ago
        ).count()
        if recent_contracts >= 5:
            alerts.append({
                'type': 'RAPID_CONTRACTS',
                'severity': 'HIGH',
                'message': f"1 soat ichida {recent_contracts} ta shartnoma tuzilgan.",
            })

        # 2. 1 kun ichida 10+ ta review yozish (Soxta reyting)
        recent_reviews = Review.objects.filter(
            reviewer=user,
            created_at__gte=one_day_ago
        ).count()
        if recent_reviews >= 10:
            alerts.append({
                'type': 'RAPID_REVIEWS',
                'severity': 'MEDIUM',
                'message': f"1 kun ichida {recent_reviews} ta reyting yozilgan.",
            })

        # 3. 1 IP dan 3+ ta har xil akkaunt kirgan
        user_ips = AuditLog.objects.filter(
            actor=user,
            timestamp__gte=one_day_ago
        ).values_list('ip_address', flat=True).distinct()

        for ip in user_ips:
            if ip:
                accounts_same_ip = AuditLog.objects.filter(
                    ip_address=ip,
                    timestamp__gte=one_day_ago
                ).values('actor').distinct().count()
                if accounts_same_ip >= 3:
                    alerts.append({
                        'type': 'SHARED_IP',
                        'severity': 'HIGH',
                        'message': f"IP {ip} dan {accounts_same_ip} ta har xil akkaunt kirgan.",
                    })
                    break  # Bitta xabar yetarli

        return alerts
