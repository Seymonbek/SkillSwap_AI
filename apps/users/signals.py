from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.db import transaction
import logging
from apps.users.models import Wallet
from apps.barter.tasks import update_user_embedding_task

logger = logging.getLogger(__name__)

User = get_user_model()
CACHE_VERSION_KEY = 'users:search_version'

@receiver(post_save, sender=User)
def clear_user_cache(sender, instance, created, **kwargs):
    """
    Foydalanuvchi ma'lumotlari o'zgarganda, keshni tozalash kerak.
    Aks holda eski ma'lumotlar ko'rinib qoladi.
    """
    update_fields = kwargs.get('update_fields')
    if update_fields and set(update_fields) == {'embedding'}:
        return

    try:
        version = cache.get(CACHE_VERSION_KEY, 1)
        cache.set(CACHE_VERSION_KEY, version + 1, None)
    except Exception:
        logger.warning("User search cache version bump failed.", exc_info=True)

    if created:
        Wallet.objects.get_or_create(user=instance)

    relevant_fields = {
        'first_name', 'last_name', 'bio', 'skills_offered', 'skills_wanted',
        'location', 'availability', 'email',
    }
    if created or update_fields is None or relevant_fields.intersection(set(update_fields)):
        transaction.on_commit(lambda: update_user_embedding_task.delay(str(instance.id)))
