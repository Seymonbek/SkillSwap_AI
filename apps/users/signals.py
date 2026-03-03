from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import User, Wallet, Review
from django.db.models import Avg


@receiver(post_save, sender=User)
def create_user_wallet(sender, instance, created, **kwargs):
    """
    Yangi foydalauvchi ro'yxatdan o'tganda avtomatik Hamyon yaratadi
    """
    # created bu true bo'ladi, agar obyekt birinchi marta yaratilayotgan bo'lsa
    if created:
        Wallet.objects.create(user=instance)

@receiver([post_save, post_delete], sender=Review)
def update_user_rating(sender, instance, **kwargs):
    """
    Har safar Review qo'shilganda yoki o'chirilganda,
    Receiver (qabul qiluvchi) ning umumiy reytingini qayta hisoblaydi.
    """
    target_user = instance.receiver
    review_type = instance.review_type

    # O'rtacha reytingni hisoblash (Avg)
    # filter(receiver=target_user, review_type=review_type)
    aggregate = Review.objects.filter(
        receiver=target_user,
        review_type=review_type
    ).aggregate(Avg('rating'))

    new_rating = aggregate['rating__avg'] or 0.0

    # User profilini yangilash
    if review_type == 'barter':
        target_user.barter_rating = round(new_rating, 1)  # 4.5
    elif review_type == 'freelance':
        target_user.freelance_rating = round(new_rating, 1)

    target_user.save(update_fields=['barter_rating', 'freelance_rating'])