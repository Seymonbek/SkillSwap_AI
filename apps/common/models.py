from django.db import models
import uuid


class SoftDeleteManager(models.Manager):
    """
    Bu manager '.objects.all()' chaqirilganda faqat 'is_delete=False' bo'lgan
    obyektlarni qaytarishni ta'minlaydi.
    """
    def get_queryset(self):
    # Super() orqali ota-klassdagi standart get_queryset'ni olib, uni filtrlash
        return super().get_queryset().filter(is_delete=False)


class BaseModel(models.Model):
    """
        Barcha modellar uchun asosiy Ota-Model (Base Model).
        Har bir jadvalda avtomatik ID (UUID) va vaqt bo'lishini ta'minlaydi.
    """

    # Xavfsizlik uchun oddiy raqamli ID emas, UUID ishlatamiz (masalan: 123e4567-e89b-12d3-a456-426614174000)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, unique=True)

    # Qachon yaratilgani avtomatik yoziladi
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan vaqt")

    # Qachon oxirgi marta tahrirlangani (avtomatik yangilanadi)
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Yanilangan vaqt")

    # Bu analitik va xavfsizlik uchun muhim masalan kimgadir pul to'lagan odamni o'chirib yubormaslik uchun bazadan o'chirmaymiz, faqat "o'chirilgan" deb belgilaymiz
    is_delete = models.BooleanField(default=False, verbose_name="O'chirilganmi")

    # Bunda .object.all() faqat aktivlarni qaytaradio
    objects = SoftDeleteManager()

    # Agar o'chirilganlari ham olish kerak bo'lsa shundan foydalanamiz
    all_objects = models.Manager()

    class Meta:
        abstract = True # Bu jadval sifatida bazada yaratilmaydi, faqat meros olish uchun xizmat qiladi
        ordering = ['-created_at']