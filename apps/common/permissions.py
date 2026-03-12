from datetime import timedelta
from django.utils import timezone

from rest_framework import permissions

class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Faqatgina ma'lumot egasiga uni o'zgartirishga ruxsat beruvchi klass.
    Boshqalar faqar o'qishi (ko'rishi) mumkin
    """

    def has_object_permission(self, request, view, obj):
        # Agar so'rov faqat o'qish uchun bo'lsa (GET, HEAD, OPTIONS), ruxsat beramiz
        if request.method in permissions.SAFE_METHODS:
            return True

        # Aks holda, o'zgartirmoqchi bo'lgan odam, obyektning egasimi tekshiramiz
        # Obyektda 'user' degan maydon bor deb hisoblaymiz

        return hasattr(obj, 'user') and obj.user == request.user

    class IsPremiumUser(permissions.BasePermission):
        """
        Faqat obunasi bor va u faol bo'lgan foydalanuvchilar uchun.
        """

        def has_permission(self, request, view):
            if not request.user.is_authenticated:
                return False

            # User modeliga 'active_subscription' property qo'shishimiz mumkin yoki shu yerdan tekshiramiz
            return request.user.subscriptions.filter(is_active=True, end_date__gt=timezone.now()).exists()


class UserActivityPermission(permissions.BasePermission):
    """
    Har bir API so'rovda Userning 'last_activity' va 'streak'ini yangilaydi.
    Bu Middleware o'rniga ishlatiladi.
    """

    def has_permission(self, request, view):
        # Faqat kirgan userlar uchun ishlaydi
        if request.user.is_authenticated:
            user = request.user
            now = timezone.now()

            # Agar last_activity bo'lmasa yoki bugun hali kirmagan bo'lsa
            if not user.last_activity or user.last_activity.date() < now.date():

                # Kecha kirgan bo'lsa -> Streak +1
                if user.last_activity and user.last_activity.date() == (now - timedelta(days=1)).date():
                    user.streak_days += 1

                # Kecha kirmagan bo'lsa -> Streak 1
                elif not user.last_activity or user.last_activity.date() < (now - timedelta(days=1)).date():
                    user.streak_days = 1

                user.last_activity = now
                user.save(update_fields=['last_activity', 'streak_days'])

            # Agar bugun kirib bo'lgan bo'lsa ham, vaqtini yangilab qo'yamiz (optional)
            else:
                user.last_activity = now
                user.save(update_fields=['last_activity'])

        return True  # Ruxsat har doim beriladi, biz shunchaki kuzatdik