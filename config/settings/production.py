"""
Production sozlamalari.
Xavfsizlik va samaradorlik uchun optimizatsiya qilingan.

Ishlatish: DJANGO_SETTINGS_MODULE=config.settings.production
"""
import os
from django.core.exceptions import ImproperlyConfigured
from .base import *  # noqa: F401, F403


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.lower() in ('true', '1', 'yes', 'on')


def env_list(name, default=''):
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(',') if item.strip()]


# ===== XAVFSIZLIK =====
DEBUG = False
SECRET_KEY = os.environ['SECRET_KEY']  # Production da MAJBURIY
ALLOWED_HOSTS = env_list('ALLOWED_HOSTS')
if not any(ALLOWED_HOSTS):
    raise ImproperlyConfigured('ALLOWED_HOSTS must be configured in production.')

# HTTPS/proxy sozlamalari.
# Reverse proxy va SSL bo'lsa quyidagi env'lar orqali yoqiladi:
# - USE_SECURE_COOKIES=True
# - SECURE_SSL_REDIRECT=True
# To'g'ridan-to'g'ri IP:8000 orqali vaqtincha admin ishlatishda secure cookie'lar
# yoqilmagan bo'lishi kerak, aks holda brauzer CSRF cookie yubormaydi.
USE_SECURE_COOKIES = env_bool('USE_SECURE_COOKIES', False)
SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', False)
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = env_bool('USE_X_FORWARDED_HOST', True)
SESSION_COOKIE_SECURE = USE_SECURE_COOKIES
CSRF_COOKIE_SECURE = USE_SECURE_COOKIES
SECURE_HSTS_SECONDS = 31536000 if USE_SECURE_COOKIES else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = USE_SECURE_COOKIES
SECURE_HSTS_PRELOAD = USE_SECURE_COOKIES

CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')

# CORS productionda aniq domenlar bilan cheklanishi kerak.
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS')
if not CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured('CORS_ALLOWED_ORIGINS must be configured in production.')

for origin in CORS_ALLOWED_ORIGINS:
    if origin.startswith('http://') or origin.startswith('https://'):
        if origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(origin)

# ===== MA'LUMOTLAR BAZASI =====
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'skillswap_db'),
        'USER': os.environ.get('DB_USER', 'skillswap_user'),
        'PASSWORD': os.environ.get('DB_PASSWORD'),
        'HOST': os.environ.get('DB_HOST', 'db'),
        'PORT': os.environ.get('DB_PORT', '5432'),
        'CONN_MAX_AGE': 600,  # Ulanishlarni 10 daqiqa keshda saqlash
        'OPTIONS': {
            'connect_timeout': 10,
        },
    }
}
if not DATABASES['default']['PASSWORD']:
    raise ImproperlyConfigured('DB_PASSWORD must be configured in production.')

# ===== KESH (REDIS) =====
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.environ.get('REDIS_CACHE_URL', 'redis://redis:6379/1'),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        }
    }
}

# ===== STATIC & MEDIA (AWS S3) =====
USE_S3 = os.environ.get('USE_S3', 'False') == 'True'

if USE_S3:
    AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY')
    AWS_STORAGE_BUCKET_NAME = os.environ.get('AWS_STORAGE_BUCKET_NAME')
    AWS_S3_REGION_NAME = 'us-east-1'
    AWS_S3_SIGNATURE_VERSION = 's3v4'
    AWS_S3_CUSTOM_DOMAIN = f'{AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com'
    AWS_S3_OBJECT_PARAMETERS = {'CacheControl': 'max-age=86400'}
    DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/media/'
    STATICFILES_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    STATIC_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/static/'
else:
    STATIC_URL = '/static/'
    STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
    MEDIA_URL = '/media/'
    MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# ===== LOGGING =====
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'filters': {
        'request_id': {
            '()': 'apps.common.logging.RequestIDFilter',
        },
    },
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} [{request_id}] {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
            'filters': ['request_id'],
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        'apps': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
