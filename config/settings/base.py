import os
from datetime import timedelta
from pathlib import Path
import os
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = 'skillswap-ai-ultra-secret-key'
DEBUG = True
ALLOWED_HOSTS = ['*']
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# 🔥 YANGI: Sentry (Xatolarni tutish)
SENTRY_DSN = os.environ.get("SENTRY_DSN", None)
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration()],
        traces_sample_rate=1.0,
        send_default_pii=True
    )


# APPS - Enterprise structure
INSTALLED_APPS = [
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third Party
    'rest_framework',
    'djoser',
    'corsheaders',
    'drf_spectacular',
    'drf_spectacular_sidecar',
    'channels',
    'django_filters',
    'rest_framework_simplejwt.token_blacklist', # 🔥 YANGI: Token Blacklist
    # Local Apps (Faqat AppConfig orqali bir marta ro'yxatdan o'tkazamiz)
    'apps.common.apps.CommonConfig',
    'apps.users.apps.UsersConfig',
    'apps.barter.apps.BarterConfig',
    'apps.freelance.apps.FreelanceConfig',
    'apps.chat.apps.ChatConfig',
    'apps.payments.apps.PaymentsConfig',
    'apps.subscriptions.apps.SubscriptionsConfig',
    'apps.notifications.apps.NotificationsConfig',
    'apps.dispute.apps.DisputeConfig',
    'apps.moderation.apps.ModerationConfig',
    'apps.search.apps.SearchConfig',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'apps.common.middleware.AuditLogMiddleware',
]

ROOT_URLCONF = 'config.urls'
CORS_ALLOW_ALL_ORIGINS = True

TEMPLATES = [
    {'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [], 'APP_DIRS': True,
     'OPTIONS': {'context_processors': ['django.template.context_processors.debug','django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages'],},
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer"
    }
}

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}

# 🔥 YANGI: Redis Kesh (Tezlikni oshirish uchun)
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": "redis://127.0.0.1:6379/1", # 1-bazani ishlatamiz (0-baza Celery uchun)
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        }
    }
}

# API Docs
REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',

    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
        'apps.common.permissions.UserActivityPermission',
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'apps.common.authentication.ActivityTrackingJWTAuthentication',
    ],
    'DEFAULT_FILTER_BACKENDS': (
            'django_filters.rest_framework.DjangoFilterBackend',
            'rest_framework.filters.SearchFilter',
            'rest_framework.filters.OrderingFilter',
        ),
    
    # 🔥 YANGI: Rate Limiting (Hujumlardan himoya)
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle'
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/minute',  # Ro'yxatdan o'tmaganlar uchun
        'user': '1000/minute',   # Ro'yxatdan o'tganlar uchun
        'auth': '5/minute', # 🔥 Login uchun juda qattiq
        'sensitive': '10/minute', # 🔥 2FA va pul yechish uchun
    }
}

SIMPLE_JWT = {
    # Tokenning "yashash" muddati (access - 5 daqiqa, refresh - 1 kun)
    # Bu xavfsizlik uchun muhim. Access token o'g'irlansa ham, 5 daqiqadan keyin yaroqsiz bo'ladi.
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=5),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True, # 🔥 YANGI: Eski tokenlarni qora ro'yxatga olish
}

# DJOSER SOZLAMALARI (Unicorn qismi)
DJOSER = {
    # Ro'yxatdan o'tish uchun ishlatiladigan serializer'ni ko'rsatamiz
    'SERIALIZERS': {
        'user_create': 'apps.users.serializers.UserCreateSerializer', # Hozir yaratamiz
        'user': 'apps.users.serializers.UserSerializer', # Hozir yaratamiz
        'current_user': 'apps.users.serializers.UserSerializer', # Hozir yaratamiz
    },
    # Foydalanuvchi qaysi maydon orqali login qilishi (email)
    'LOGIN_FIELD': 'email',
    # Registratsiyada parolni takroran kiritishni talab qilish
    'USER_CREATE_PASSWORD_RETYPE': True,
    # Parolni tiklash uchun email yuborish (hozircha False, keyin yoqamiz)
    'SEND_ACTIVATION_EMAIL': False,
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'SkillSwap AI API',
    'DESCRIPTION': 'Vaqtni Bilimga, Bilimni Kapitalga aylantiruvchi tizim',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    # ❗️ MANA SHU QATOR MO'JIZA YARATADI:
    # URL dagi /api/v1/ dan keyingi so'zni (masalan: auth, barter) avtomatik Papka (Tag) qiladi!
    'SCHEMA_PATH_PREFIX': r'/api/v1/',

    'SWAGGER_UI_SETTINGS': {
        'deepLinking': True,
        'persistAuthorization': True,  # Tokenni eslab qoladi
        'displayOperationId': False,
        'filter': True,  # ❗️ Tepadagi qidiruv (Search) panelini yoqadi
    },
    
    # 🔥 YANGI: Enum nomlarini to'g'rilash (Warninglarni yo'qotish uchun)
    'ENUM_NAME_OVERRIDES': {
        'DisputeResolutionEnum': 'apps.dispute.models.Dispute.RESOLUTION_CHOICES',
        'DisputeStatusEnum': 'apps.dispute.models.Dispute.STATUS_CHOICES',
    }
}

 # Agar .env faylda bo'lmasa, default qilib 'dummy' qiymat oladi (Server qulamasligi uchun)
STRIPE_PUBLIC_KEY = os.getenv("STRIPE_PUBLIC_KEY", "pk_test_dummy_value")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "sk_test_dummy_value")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "whsec_dummy_value")


AUTH_USER_MODEL = 'users.User'
LANGUAGE_CODE = 'uz-uz'
TIME_ZONE = 'Asia/Tashkent'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'




CELERY_BROKER_URL = 'redis://127.0.0.1:6379/0'  # Redis manzili
CELERY_RESULT_BACKEND = 'redis://127.0.0.1:6379/0'
CELERY_ACCEPT_CONTENT = ['application/json']
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Asia/Tashkent' # O'zbekiston vaqti bilan ishlashi uchun

# Scheduled tasks (Har kuni ishlaydigan vazifalar)
CELERY_BEAT_SCHEDULE = {
    'check_subscriptions_daily': {
        'task': 'apps.subscriptions.tasks.check_expired_subscriptions',
        'schedule': 86400.0, # Har 24 soatda (yoki crontab ishlatish mumkin)
    },
    # 🔥 YANGI ROBOT
    'check_streaks_daily': {
        'task': 'apps.users.tasks.check_user_streaks',
        'schedule': 86400.0, # Har 24 soatda
    },
}
