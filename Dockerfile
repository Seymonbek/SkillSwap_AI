# ==============================
# SkillSwap AI — Production Dockerfile
# ==============================
FROM python:3.12-slim AS base

ARG SECRET_KEY=skillswap-build-secret-key-not-for-runtime
ARG ALLOWED_HOSTS=localhost,127.0.0.1
ARG CORS_ALLOWED_ORIGINS=http://localhost
ARG DB_PASSWORD=build_dummy_password

# Tizim kutubxonalari (PostgreSQL, magic uchun)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    libmagic1 \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Ish papkasi
WORKDIR /app

# Avval faqat requirements ni ko'chirib, keshlaymiz (tezlashi uchun)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Loyiha kodini ko'chiramiz
COPY . .

# Static fayllarni yig'amiz (Xato bersa bildirish uchun || true olib tashlandi va SECRET_KEY qo'shildi)
RUN SECRET_KEY=$SECRET_KEY \
    ALLOWED_HOSTS=$ALLOWED_HOSTS \
    CORS_ALLOWED_ORIGINS=$CORS_ALLOWED_ORIGINS \
    DB_PASSWORD=$DB_PASSWORD \
    python manage.py collectstatic --noinput --settings=config.settings.production
# Port (Daphne ASGI server)
EXPOSE 8000

# Daphne bilan ishga tushiramiz (ASGI — WebSocket ham ishlaydi)
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
