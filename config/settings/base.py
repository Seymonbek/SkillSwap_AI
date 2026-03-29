from datetime import timedelta
from pathlib import Path
import os
from django.core.exceptions import ImproperlyConfigured
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.lower() in ('true', '1', 'yes', 'on')


settings_module = os.environ.get('DJANGO_SETTINGS_MODULE', '')
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    if settings_module.endswith('.local'):
        SECRET_KEY = 'skillswap-ai-local-development-secret-key-2026'
    else:
        raise ImproperlyConfigured('SECRET_KEY environment variable is required outside local settings.')

DEBUG = os.environ.get('DEBUG', 'False').lower() in ('true', '1', 'yes')
ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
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
    'unfold',  # Django Unfold Admin
    'unfold.contrib.filters',
    'unfold.contrib.forms',
    'unfold.contrib.inlines',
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
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'apps.common.middleware.RequestIDMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'apps.common.middleware.AuditLogMiddleware',
]

ROOT_URLCONF = 'config.urls'
# Production da CORS_ALLOWED_ORIGINS ishlatiladi, dev da hammaga ruxsat
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = os.environ.get('CORS_ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(',')

TEMPLATES = [
    {'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [], 'APP_DIRS': True,
     'OPTIONS': {'context_processors': ['django.template.context_processors.debug','django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages'],},
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [os.environ.get('REDIS_URL', 'redis://127.0.0.1:6379/2')],
        },
    }
}

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'skillswap_db'),
        'USER': os.environ.get('DB_USER', 'skillswap_user'),
        'PASSWORD': os.environ.get('DB_PASSWORD', 'skillswap_pass'),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.environ.get('REDIS_CACHE_URL', 'redis://127.0.0.1:6379/1'),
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
    'PERMISSIONS': {
        'user_create': ['rest_framework.permissions.AllowAny'],
        'activation': ['rest_framework.permissions.AllowAny'],
        'resend_activation': ['rest_framework.permissions.AllowAny'],
        'password_reset': ['rest_framework.permissions.AllowAny'],
        'password_reset_confirm': ['rest_framework.permissions.AllowAny'],
        'set_password': ['rest_framework.permissions.IsAuthenticated'],
        'user': ['rest_framework.permissions.IsAuthenticated'],
        'user_list': ['rest_framework.permissions.IsAdminUser'],
    },
    # Foydalanuvchi qaysi maydon orqali login qilishi (email)
    'LOGIN_FIELD': 'email',
    # Registratsiyada parolni takroran kiritishni talab qilish
    'USER_CREATE_PASSWORD_RETYPE': True,
    'ACTIVATION_URL': 'activate/{uid}/{token}',
    # Parolni tiklash oyansina link yuborish
    'PASSWORD_RESET_CONFIRM_URL': 'password/reset/confirm/{uid}/{token}',
    # Productionda email aktivatsiyani env orqali boshqaramiz.
    # Default holatda friction kamroq bo'lishi uchun foydalanuvchi darrov active bo'ladi.
    'SEND_ACTIVATION_EMAIL': env_bool('SEND_ACTIVATION_EMAIL', False),
    'SEND_CONFIRMATION_EMAIL': env_bool('SEND_CONFIRMATION_EMAIL', False),
    'PASSWORD_CHANGED_EMAIL_CONFIRMATION': env_bool('PASSWORD_CHANGED_EMAIL_CONFIRMATION', True),
}

# 📧 EMAIL SOZLAMALARI (Gmail SMTP)
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', 587))
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True') == 'True'
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER

SPECTACULAR_SETTINGS = {
    'TITLE': 'SkillSwap AI API',
    'DESCRIPTION': 'Barter ta\'lim va Freelance xizmatlari loyihasi',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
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
        'JobStatusEnum': 'apps.freelance.models.Job.STATUS_CHOICES',
        'ContractStatusEnum': 'apps.freelance.models.Contract.STATUS_CHOICES',
        'MilestoneStatusEnum': 'apps.freelance.models.Milestone.STATUS_CHOICES',
        'WorkSubmissionStatusEnum': 'apps.freelance.models.WorkSubmission.STATUS_CHOICES',
        'ProposalStatusEnum': 'apps.freelance.models.Proposal.STATUS_CHOICES',
        'BarterSessionStatusEnum': 'apps.barter.models.BarterSession.STATUS_CHOICES',
        'MentorshipRequestStatusEnum': 'apps.barter.models.MentorshipRequest.STATUS_CHOICES',
        'KYCStatusEnum': 'apps.users.models.KYC.STATUS_CHOICES',
        'DisputeStatusEnum': 'apps.dispute.models.Dispute.STATUS_CHOICES',
        'DisputeResolutionEnum': 'apps.dispute.models.Dispute.RESOLUTION_CHOICES',
        'PaymentTransactionStatusEnum': 'apps.payments.models.PaymentTransaction.STATUS_CHOICES',
        'PayoutRequestStatusEnum': 'apps.payments.models.PayoutRequest.STATUS_CHOICES',
        'VideoCallStatusEnum': 'apps.chat.call_models.VideoCall.STATUS_CHOICES',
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
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ===== DJANGO UNFOLD ADMIN PANEL SOZLAMALARI =====
UNFOLD = {
    "SITE_TITLE": "SkillSwap AI",
    "SITE_HEADER": "SkillSwap AI Admin",
    "SITE_URL": "/",
    # "SITE_ICON": lambda request: "/static/icon.svg",  # Logo fayl qo'shsangiz yoqing
    "SITE_SYMBOL": "swap_horiz",  # Material Symbols icon
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,

    "THEME": "dark",  # Default dark mode

    "COLORS": {
        "primary": {
            "50": "236 253 245",
            "100": "209 250 229",
            "200": "167 243 208",
            "300": "110 231 183",
            "400": "52 211 153",
            "500": "16 185 129",
            "600": "5 150 105",
            "700": "4 120 87",
            "800": "6 95 70",
            "900": "4 78 56",
            "950": "2 44 34",
        },
    },

    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": "Boshqaruv paneli",
                "separator": True,
                "items": [
                    {
                        "title": "Bosh sahifa",
                        "icon": "dashboard",
                        "link": "/admin/",
                    },
                ],
            },
            {
                "title": "Foydalanuvchilar",
                "separator": True,
                "items": [
                    {
                        "title": "Foydalanuvchilar",
                        "icon": "people",
                        "link": "/admin/users/user/",
                    },
                    {
                        "title": "Hamyonlar",
                        "icon": "account_balance_wallet",
                        "link": "/admin/users/wallet/",
                    },
                    {
                        "title": "KYC Tasdiqlash",
                        "icon": "verified_user",
                        "link": "/admin/users/kyc/",
                    },
                    {
                        "title": "Izohlar va Baholar",
                        "icon": "star_rate",
                        "link": "/admin/users/review/",
                    },
                ],
            },
            {
                "title": "Barter va Mentorlik",
                "separator": True,
                "items": [
                    {
                        "title": "Barter Sessiyalar",
                        "icon": "sync_alt",
                        "link": "/admin/barter/bartersession/",
                    },
                    {
                        "title": "Mentorlik So'rovlari",
                        "icon": "school",
                        "link": "/admin/barter/mentorshiprequest/",
                    },
                ],
            },
            {
                "title": "Freelance",
                "separator": True,
                "items": [
                    {
                        "title": "Ishlar (Jobs)",
                        "icon": "work",
                        "link": "/admin/freelance/job/",
                    },
                    {
                        "title": "Takliflar",
                        "icon": "description",
                        "link": "/admin/freelance/proposal/",
                    },
                    {
                        "title": "Shartnomalar",
                        "icon": "handshake",
                        "link": "/admin/freelance/contract/",
                    },
                    {
                        "title": "Bosqichlar",
                        "icon": "flag",
                        "link": "/admin/freelance/milestone/",
                    },
                    {
                        "title": "Topshiriqlar",
                        "icon": "upload_file",
                        "link": "/admin/freelance/worksubmission/",
                    },
                ],
            },
            {
                "title": "Xabarlar va Qo'ng'iroqlar",
                "separator": True,
                "items": [
                    {
                        "title": "Chat Xonalari",
                        "icon": "chat",
                        "link": "/admin/chat/chatroom/",
                    },
                    {
                        "title": "Xabarlar",
                        "icon": "message",
                        "link": "/admin/chat/message/",
                    },
                    {
                        "title": "Video Qo'ng'iroqlar",
                        "icon": "videocam",
                        "link": "/admin/chat/videocall/",
                    },
                ],
            },
            {
                "title": "Moliya",
                "separator": True,
                "items": [
                    {
                        "title": "Tranzaksiyalar",
                        "icon": "payments",
                        "link": "/admin/payments/paymenttransaction/",
                    },
                    {
                        "title": "Pul Yechish",
                        "icon": "currency_exchange",
                        "link": "/admin/payments/payoutrequest/",
                    },
                    {
                        "title": "Obuna Rejalari",
                        "icon": "loyalty",
                        "link": "/admin/subscriptions/subscriptionplan/",
                    },
                    {
                        "title": "Foydalanuvchi Obunalari",
                        "icon": "card_membership",
                        "link": "/admin/subscriptions/usersubscription/",
                    },
                ],
            },
            {
                "title": "Tizim",
                "separator": True,
                "items": [
                    {
                        "title": "Bildirishnomalar",
                        "icon": "notifications",
                        "link": "/admin/notifications/notification/",
                    },
                    {
                        "title": "Nizolar",
                        "icon": "gavel",
                        "link": "/admin/dispute/dispute/",
                    },
                    {
                        "title": "Audit Jurnali",
                        "icon": "history",
                        "link": "/admin/common/auditlog/",
                    },
                    {
                        "title": "Platforma Sozlamalari",
                        "icon": "settings",
                        "link": "/admin/common/platformsettings/",
                    },
                ],
            },
            {
                "title": "Autentifikatsiya",
                "separator": True,
                "items": [
                    {
                        "title": "Guruhlar",
                        "icon": "group",
                        "link": "/admin/auth/group/",
                    },
                ],
            },
        ],
    },
}


# ☁️ CLOUD STORAGE (AWS S3) SOZLAMALARI
USE_S3 = os.getenv('USE_S3') == 'True'

if USE_S3:
    # AWS asosiy kalitlari
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
    AWS_STORAGE_BUCKET_NAME = os.getenv('AWS_STORAGE_BUCKET_NAME')
    
    # AWS xavfsizlik va caching
    AWS_DEFAULT_ACL = None
    AWS_S3_FILE_OVERWRITE = False
    
    # URL sozlamalari
    AWS_S3_CUSTOM_DOMAIN = f'{AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com'
    
    # Django storages ulanishi
    DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
    
    # Media fayllar URL'i S3 orqali
    MEDIA_URL = f'https://{AWS_S3_CUSTOM_DOMAIN}/'


# Email sozlamalari (env orqali boshqariladi)
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', 587))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'SkillSwap AI <noreply@skillswap.ai>')

# Logging konfiguratsiyasi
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
            'format': '[{asctime}] {levelname} [{request_id}] {name} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
            'filters': ['request_id'],
        },
        'file': {
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'skillswap.log',
            'formatter': 'verbose',
            'filters': ['request_id'],
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        'apps': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}




CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://127.0.0.1:6379/0')
CELERY_ACCEPT_CONTENT = ['application/json']
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Asia/Tashkent'

# Scheduled tasks (Avtomatlashtirilgan vazifalar)
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    # Har kuni soat 00:00 da obunalarni tekshirish
    'check_subscriptions_daily': {
        'task': 'apps.subscriptions.tasks.check_expired_subscriptions',
        'schedule': crontab(hour=0, minute=0),
    },
    # Har kuni soat 00:30 da streakni tekshirish
    'check_streaks_daily': {
        'task': 'apps.users.tasks.check_user_streaks',
        'schedule': crontab(hour=0, minute=30),
    },
    # 🔥 Har kuni soat 01:00 da Trust Score qayta hisoblash (BATCH REJIMDA)
    'recalculate_trust_scores_daily': {
        'task': 'apps.moderation.tasks.recalculate_trust_scores',
        'schedule': crontab(hour=1, minute=0),
    },
    # 🔥 Har soatda firibgarlikni tekshirish
    'run_fraud_detection_hourly': {
        'task': 'apps.moderation.tasks.run_fraud_detection',
        'schedule': crontab(minute=0),  # Har soatning 0-daqiqasida
    },
    # 🧊 Har dushanbada soat 03:00 da faol bo'lmaganlar tokenini MUZLATISH (Freeze)
    'freeze_inactive_tokens_weekly': {
        'task': 'apps.barter.tasks.freeze_inactive_tokens',
        'schedule': crontab(hour=3, minute=0, day_of_week=1),  # Dushanba
    },
    # 🗑️ Har kuni soat 04:00 da eski media fayllarni tozalash
    'cleanup_old_media_daily': {
        'task': 'apps.common.tasks.cleanup_old_media',
        'schedule': crontab(hour=4, minute=0),
    },
}
