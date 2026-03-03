from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Proposal, Contract

@receiver(post_save, sender=Proposal)
def create_contract_on_accepted(sender, instance, created, **kwargs):
    # Agar taklif qabul qilinsa va bu taklif uchun hali shartnoma yo'q bo'lsa:
    if instance.status == 'ACCEPTED' and not hasattr(instance.job, 'contract'):
        Contract.objects.create(
            job=instance.job,
            client=instance.job.client,
            freelance=instance.freelance,
            total_amount=instance.proposed_price,
            status='ACTIVE'
        )
        # Shu bilan birga Asosiy ishni "Jarayonda" ga o'tkazamiz
        instance.job.status = 'IN_PROGRESS'
        instance.job.save()