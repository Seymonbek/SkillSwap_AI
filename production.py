import os

from config.settings.base import BASE_DIR

# 1. AWS S3 KALITLARI (Bularni .env fayldan oladi)
AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY')
AWS_STORAGE_BUCKET_NAME = os.environ.get('AWS_STORAGE_BUCKET_NAME')
AWS_S3_REGION_NAME = 'us-east-1'  # Yoki o'zingning regioning
AWS_S3_SIGNATURE_VERSION = 's3v4'

# 2. FAYL SOZLAMALARI
# Agar .env faylda USE_S3=True bo'lsa, Bulutni ishlatamiz.
# Bo'lmasa (lokalda), oddiy papkani ishlatamiz.
USE_S3 = os.environ.get('USE_S3') == 'True'

if USE_S3:
    # Statik fayllar (CSS, JS) va Media (Rasmlar) S3 da turadi
    AWS_S3_CUSTOM_DOMAIN = f'{AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com'
    AWS_S3_OBJECT_PARAMETERS = {
        'CacheControl': 'max-age=86400',  # 1 kun keshda turadi (Sayt tez ishlashi uchun)
    }

    # Media fayllar (User yuklaganlar)
    DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/media/'

    # Static fayllar (Admin panel dizayni)
    STATICFILES_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    STATIC_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/static/'
else:
    # Oddiy rejim (Kompyuterda ishlash uchun)
    STATIC_URL = '/static/'
    STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

    MEDIA_URL = '/media/'
    MEDIA_ROOT = os.path.join(BASE_DIR, 'media')