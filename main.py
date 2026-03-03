import os
from pathlib import Path


def create_file(path, content):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content.strip())
    print(f"✅ Yaraldi: {path}")


def build_full_backend():
    # Hozirgi turgan papka (Root)
    root = os.getcwd()
    print(f"📂 Loyiha qurilmoqda: {root}")

    # 1. Requirements
    create_file("requirements.txt", """
Django==5.0.2
djangorestframework==3.14.0
django-cors-headers==4.3.1
drf-spectacular==0.27.1
psycopg2-binary==2.9.9
Pillow==10.2.0
daphne==4.0.0
django-environ==0.11.2
""")

    # 2. Config Settings (base.py)
    create_file("config/settings/base.py", """
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = 'skillswap-ai-ultra-secret-key'
DEBUG = True
ALLOWED_HOSTS = ['*']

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
    'corsheaders',
    'drf_spectacular',
    # Local Apps (Full path naming)
    'apps.common.apps.CommonConfig',
    'apps.users.apps.UsersConfig',
    'apps.barter.apps.BarterConfig',
    'apps.freelance.apps.FreelanceConfig',
    'apps.chat.apps.ChatConfig',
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

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}

# API Docs
REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'SkillSwap AI API',
    'DESCRIPTION': 'Enterprise Hybrid Marketplace Backend (Barter & Freelance)',
    'VERSION': '1.0.0',
}

AUTH_USER_MODEL = 'users.User'
LANGUAGE_CODE = 'uz-uz'
TIME_ZONE = 'Asia/Tashkent'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
""")

    create_file("config/settings/local.py", "from .base import *")

    # 3. URLs & Swagger
    create_file("config/urls.py", """
from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    # Swagger
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    # API Routes
    path('api/v1/users/', include('apps.users.urls')),
    path('api/v1/barter/', include('apps.barter.urls')),
    path('api/v1/freelance/', include('apps.freelance.urls')),
]
""")

    # 4. App Generator (Modular Monolith)
    apps = ['common', 'users', 'barter', 'freelance', 'chat']
    for app in apps:
        create_file(f"apps/{app}/__init__.py", "")
        create_file(f"apps/{app}/apps.py",
                    f"from django.apps import AppConfig\nclass {app.capitalize()}Config(AppConfig):\n    default_auto_field = 'django.db.models.BigAutoField'\n    name = 'apps.{app}'")
        create_file(f"apps/{app}/urls.py", "from django.urls import path, include\nurlpatterns = []")

        # models.py uchun users alohida, qolganlar standart
        if app == 'users':
            create_file("apps/users/models.py", """
from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid

class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    token_balance = models.DecimalField(max_digits=12, decimal_places=2, default=50.00)
    fiat_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    is_verified = models.BooleanField(default=False)
""")
            create_file("apps/users/urls.py", """
from django.urls import path
from rest_framework.routers import DefaultRouter
# views va serializers hali bo'sh, lekin importga tayyor
urlpatterns = []
""")
        else:
            create_file(f"apps/{app}/models.py", "from django.db import models")

    # 5. Root management files
    create_file("manage.py", """
#!/usr/bin/env python
import os
import sys
def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.local')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError("Django topilmadi!") from exc
    execute_from_command_line(sys.argv)
if __name__ == '__main__':
    main()
""")

    create_file("config/wsgi.py",
                "import os; from django.core.wsgi import get_wsgi_application; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.local'); application = get_wsgi_application()")
    create_file("config/asgi.py",
                "import os; from django.core.asgi import get_asgi_application; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.local'); application = get_asgi_application()")

    print("\n✅ SKRIPT MUVAFFAQIYATLI TUGADI!")
    print("\n--- ENDI BU BUYRUQLARNI TERMINALDA YOZING ---")
    print("1. pip install -r requirements.txt")
    print("2. python manage.py makemigrations users barter freelance chat common")
    print("3. python manage.py migrate")
    print("4. python manage.py runserver")
    print("\n🔗 Swagger (Hujjatlar): http://127.0.0.1:8000/api/docs/")


if __name__ == "__main__":
    build_full_backend()