from django.db.models import Count
from apps.common.models import AuditLog
from apps.users.models import Review

class FraudDetectionService:
    """
    Firibgarlik va soxta reytinglarni aniqlash xizmati.
    "Kuzatuvchi Ko'z" (The Watcher)
    """

    @staticmethod
    def check_collusion(user1, user2):
        """
        Ikki foydalanuvchi o'rtasida til biriktirish (Collusion) borligini tekshiradi.
        """
        # 1. IP Manzil tekshiruvi (AuditLog dan)
        user1_ips = AuditLog.objects.filter(actor=user1).values_list('ip_address', flat=True).distinct()
        user2_ips = AuditLog.objects.filter(actor=user2).values_list('ip_address', flat=True).distinct()
        
        common_ips = set(user1_ips) & set(user2_ips)
        if common_ips:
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
        """
        # Masalan: 1 soat ichida 10 ta shartnoma tuzish (imkonsiz)
        # Yoki bitta IP dan 5 ta har xil akkauntga kirish
        pass # Kelajakda murakkab AI logikasi qo'shiladi