"""
⚡ EVENT-DRIVEN TRUST SCORE — Signal orqali avtomatik yangilanadi.
Review yaratilganda yoki KYC tasdiqlanganda, faqat o'sha bitta userni hisoblaydi.
Shunda 10 million user bo'lsa ham, DB ga yuklama bo'lmaydi.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender='users.Review')
def update_trust_score_on_review(sender, instance, created, **kwargs):
    """Yangi baho (Review) yaratilganda, baho oluvchining Trust Score'ini qayta hisoblaydi."""
    if created:
        from apps.moderation.tasks import recalculate_trust_score_for_user
        # Celery orqali orqa fonda hisoblaydi (API javobini sekinlashtirmaydi)
        recalculate_trust_score_for_user.delay(str(instance.receiver.id))


@receiver(post_save, sender='users.KYC')
def update_trust_score_on_kyc(sender, instance, **kwargs):
    """KYC tasdiqlanganda, foydalanuvchining Trust Score'ini qayta hisoblaydi."""
    if instance.status == 'APPROVED':
        from apps.moderation.tasks import recalculate_trust_score_for_user
        recalculate_trust_score_for_user.delay(str(instance.user.id))
