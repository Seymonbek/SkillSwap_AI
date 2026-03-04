from rest_framework.throttling import UserRateThrottle, AnonRateThrottle

class AuthScopeThrottle(AnonRateThrottle):
    """
    Login va Registratsiya uchun maxsus cheklov.
    Anonim foydalanuvchilar uchun juda qattiq bo'lishi kerak.
    """
    scope = 'auth'

class SensitiveScopeThrottle(UserRateThrottle):
    """
    O'ta muhim amallar uchun (2FA, Pul yechish, Parol o'zgartirish).
    """
    scope = 'sensitive'