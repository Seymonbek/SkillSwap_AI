from django.contrib.auth.models import BaseUserManager


class CustomUserManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        # 1. Xavfsizlik: Email kiritilmagan bo'lsa, xatolik beramiz.
        if not email:
            raise ValueError("Email kiritilishi shart!")

        # 2. Standartlashtirish: Emailni kichik harflarga o'tkazamiz (User@Mail.com -> user@mail.com)
        email = self.normalize_email(email)

        # 3. User obyektini xotirada yaratamiz
        user = self.model(email=email, **extra_fields)

        # 4. Parolni shifrlash (heshlash). Parol bazada ochiq matnda saqlanmasligi shart!
        user.set_password(password)

        # 5. Bazaga saqlash
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        # Superadmin uchun kerakli ruxsatlarni avtomatik yoqib qo'yamiz
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        return self.create_user(email, password, **extra_fields)