"""
🗑️ MEDIA LIFECYCLE — Eski va keraksiz media fayllarni avtomat tozalash.
Storage Bankruptcy dan himoya qiladi.
"""
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
import os
import logging

logger = logging.getLogger('apps')


@shared_task
def cleanup_old_media():
    """
    Har kuni soat 04:00 da ishlaydi:
    1. Yopilgan nizolarning dalillarini (90 kundan keyin) o'chiradi
    2. Rad etilgan KYC hujjatlarini (30 kundan keyin) o'chiradi
    
    Bu Storage Bankruptcy dan himoya qiladi:
    - AWS S3 da ortiqcha pul to'lamaslik
    - Disk joy tugamaslik
    """
    from apps.common.models import PlatformSettings
    
    settings_obj = PlatformSettings.load()
    retention_days = settings_obj.media_retention_days
    cutoff = timezone.now() - timedelta(days=retention_days)
    deleted_count = 0

    # 1. Yopilgan nizolarning eski dalillarini tozalash
    try:
        from apps.dispute.models import Dispute, DisputeEvidence
        
        old_disputes = Dispute.objects.filter(
            status='RESOLVED',
            updated_at__lt=cutoff
        )
        
        for dispute in old_disputes:
            evidences = DisputeEvidence.objects.filter(dispute=dispute)
            for evidence in evidences:
                if evidence.file:
                    # Faylni diskdan o'chirish
                    if os.path.isfile(evidence.file.path):
                        os.remove(evidence.file.path)
                        deleted_count += 1
                    evidence.file = None
                    evidence.save(update_fields=['file'])
    except Exception as e:
        logger.warning(f"Dispute evidence cleanup error: {e}")

    # 2. Rad etilgan KYC hujjatlarini tozalash (30 kundan keyin)
    try:
        from apps.users.models import KYC
        
        kyc_cutoff = timezone.now() - timedelta(days=30)
        old_kyc = KYC.objects.filter(
            status='REJECTED',
            updated_at__lt=kyc_cutoff
        )
        
        for kyc in old_kyc:
            for field in ['document_photo', 'selfie_photo']:
                file_field = getattr(kyc, field)
                if file_field:
                    try:
                        if os.path.isfile(file_field.path):
                            os.remove(file_field.path)
                            deleted_count += 1
                    except Exception:
                        pass
    except Exception as e:
        logger.warning(f"KYC cleanup error: {e}")

    logger.info(f"Media cleanup: {deleted_count} ta fayl o'chirildi.")
    return f"{deleted_count} ta eski media fayl tozalandi."
