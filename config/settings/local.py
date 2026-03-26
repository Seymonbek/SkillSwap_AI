"""
Lokal ishlab chiqish uchun sozlamalar.
SQLite va InMemory Channel Layer ishlatadi — PostgreSQL/Redis shart emas.

Ishlatish: python manage.py runserver --settings=config.settings.local
"""
from .base import *  # noqa: F401, F403

DEBUG = True

# Lokal da SQLite ishlatamiz (PostgreSQL o'rnatish shart emas)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Lokal da InMemory Channel Layer (Redis shart emas)
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer"
    }
}

# Lokal va test muhitida Redis talab qilinmasin.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "skillswap-local-cache",
    }
}

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Lokal da barcha originlardan ruxsat beramiz
CORS_ALLOW_ALL_ORIGINS = True

# Lokal da emaillar konsolga (terminalga) chiqadi
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Lokal da logging faylga yozilmasin
LOGGING = {}

# Local test/run muhitida WhiteNoise static root warning bermasin.
STATIC_ROOT = '/tmp/skillswap-staticfiles'
