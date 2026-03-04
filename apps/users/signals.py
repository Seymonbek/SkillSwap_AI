from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.cache import cache
from django.contrib.auth import get_user_model

User = get_user_model()

@receiver(post_save, sender=User)
def clear_user_cache(sender, instance, **kwargs):
    """
    Foydalanuvchi ma'lumotlari o'zgarganda, keshni tozalash kerak.
    Aks holda eski ma'lumotlar ko'rinib qoladi.
    """
    # MentorFreelancerViewSet da ishlatilgan keshni tozalash qiyin (chunki u URL ga bog'liq).
    # Shuning uchun butun keshni tozalash eng ishonchli yo'l (yoki maxsus key ishlatish kerak).
    # Hozircha oddiy yechim:
    cache.clear() 
    # Kelajakda faqat shu userga tegishli keshni tozalashni optimallashtiramiz.