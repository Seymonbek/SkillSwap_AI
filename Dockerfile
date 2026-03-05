# ==============================
# SkillSwap AI — Production Dockerfile
# ==============================
FROM python:3.12-slim AS base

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

# Static fayllarni yig'amiz
RUN python manage.py collectstatic --noinput --settings=config.settings.production 2>/dev/null || true

# Port (Daphne ASGI server)
EXPOSE 8000

# Daphne bilan ishga tushiramiz (ASGI — WebSocket ham ishlaydi)
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
