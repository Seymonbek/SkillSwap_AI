# SkillSwap AI Backend

SkillSwap AI Backend is the Django-based API and real-time services layer for the SkillSwap platform. It powers user authentication, barter and mentorship workflows, freelance job flows, payments, subscriptions, notifications, disputes, moderation, search, AI-assisted features, and admin operations.

This repository exposes both REST endpoints and WebSocket endpoints, and supports asynchronous background processing through Celery.

## Core Capabilities

- Email-based JWT authentication with refresh-token rotation
- Optional 2FA login verification
- User profile, portfolio, review, wallet, and KYC flows
- Barter sessions and mentorship requests
- Freelance jobs, proposals, contracts, milestones, and submissions
- Real-time chat and call signaling over WebSockets
- Notifications via REST and WebSocket
- Stripe-backed payment flows and subscription management
- Moderation, fraud detection, dispute handling, and audit logging
- AI-assisted search, matchmaking, KYC verification, and freelance helper features
- Admin panel powered by Django Unfold

## Tech Stack

- Python 3.12
- Django 5
- Django REST Framework
- Djoser
- Simple JWT
- Django Channels
- Daphne
- Celery
- Redis
- PostgreSQL
- drf-spectacular
- Stripe
- boto3 + django-storages
- Sentry
- Google Gemini SDK

## Repository Structure

```text
.
├── apps/
│   ├── barter/          # Barter sessions and mentorship
│   ├── chat/            # Chat rooms, messages, calls, WebSocket consumers
│   ├── common/          # Shared middleware, permissions, audit, settings, tasks
│   ├── dispute/         # Dispute management
│   ├── freelance/       # Jobs, proposals, contracts, milestones, submissions
│   ├── moderation/      # Trust score, fraud detection, moderation workflows
│   ├── notifications/   # Notification API and WebSocket consumer
│   ├── payments/        # Wallet, payment intents, payouts, Stripe webhook
│   ├── search/          # Search and AI-assisted search helpers
│   ├── subscriptions/   # Subscription plans and user subscriptions
│   └── users/           # Auth, profile, KYC, portfolio, reviews, skill tests
├── config/
│   ├── settings/        # base, local, production settings
│   ├── asgi.py          # ASGI entrypoint for HTTP + WebSockets
│   ├── celery.py        # Celery app definition
│   └── urls.py          # API routes, docs, auth, media serving
├── docker-compose.yaml  # Production-oriented local stack
├── Dockerfile           # Daphne-based production image
├── manage.py            # Django management entrypoint
├── requirements.txt
└── schema.yml           # Committed OpenAPI schema snapshot
```

## Runtime Architecture

### HTTP API

- Served by Django
- Exposed through REST endpoints under `/api/v1/`
- OpenAPI docs available through drf-spectacular

### Real-Time Layer

- ASGI served through Daphne
- Django Channels handles WebSockets
- WebSocket auth uses `?token=<access_token>` query parameter

### Background Jobs

- Celery worker executes async jobs
- Celery Beat schedules recurring platform jobs
- Redis is used for broker/result backend in non-local environments

### Storage

- Local development can use filesystem-based media
- Production can use local storage or AWS S3, depending on `USE_S3`

## Main Endpoint Groups

Base runtime docs:

- `/` redirects to `/api/docs/`
- `/api/docs/` Swagger UI
- `/api/redoc/` ReDoc
- `/api/schema/` OpenAPI schema
- `/admin/` Django admin

Main API groups:

- `/api/v1/auth/`
- `/api/v1/users/`
- `/api/v1/barter/`
- `/api/v1/freelance/`
- `/api/v1/chat/`
- `/api/v1/payments/`
- `/api/v1/subscriptions/`
- `/api/v1/notifications/`
- `/api/v1/dispute/`
- `/api/v1/moderation/`
- `/api/v1/search/`
- `/api/v1/common/`

Custom auth endpoints:

- `/api/v1/auth/jwt/create/`
- `/api/v1/auth/jwt/2fa/verify/`
- `/api/v1/auth/logout/`

WebSocket endpoints:

- `/ws/chat/<room_id>/`
- `/ws/call/<room_id>/`
- `/ws/notifications/`

## Prerequisites

### Minimal Local Development

For the fastest local start, you only need:

- Python 3.12
- `venv`
- `pip`

The default local settings use:

- SQLite instead of PostgreSQL
- in-memory Channels instead of Redis
- local memory cache instead of Redis cache
- eager Celery execution instead of separate worker processes
- console email backend instead of SMTP

### Full Production-Like Development

For a closer-to-production setup, use:

- Python 3.12
- PostgreSQL 16
- Redis 7
- Docker and Docker Compose

## Quick Start: Local Development

This is the simplest way to run the backend for active development.

1. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run database migrations:

```bash
python manage.py migrate
```

4. Start the development server:

```bash
python manage.py runserver
```

5. Open the docs:

```text
http://127.0.0.1:8000/api/docs/
```

### Local Development Notes

- `manage.py` defaults to `config.settings.local`
- local settings do not require PostgreSQL or Redis
- local emails are printed to the console
- Celery tasks run eagerly in-process under local settings

## Quick Start: Docker Compose

The repository ships with a multi-service Docker Compose setup containing:

- PostgreSQL
- Redis
- Django web service
- Celery worker
- Celery beat

### Start the Stack

1. Create or update `.env` in the repository root
2. Build and start services:

```bash
docker compose up --build
```

3. Run migrations inside the web container:

```bash
docker compose exec web python manage.py migrate --settings=config.settings.production
```

4. Open the API docs:

```text
http://127.0.0.1:8000/api/docs/
```

### Important Docker Notes

- `docker-compose.yaml` does not auto-run migrations
- the web service runs Daphne on port `8000`
- Redis is used for channels, cache, and Celery
- the compose setup expects `.env` to exist

## Environment Variables

The backend reads configuration directly from environment variables.

### Recommended `.env` Template

```bash
DJANGO_SETTINGS_MODULE=config.settings.production
SECRET_KEY=replace-with-a-long-random-secret
DEBUG=False
ALLOWED_HOSTS=api.example.com,localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=https://app.example.com,http://localhost:5173

DB_NAME=skillswap_db
DB_USER=skillswap_user
DB_PASSWORD=replace-me
DB_HOST=localhost
DB_PORT=5432

REDIS_URL=redis://localhost:6379/2
REDIS_CACHE_URL=redis://localhost:6379/1
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@example.com
EMAIL_HOST_PASSWORD=replace-me
DEFAULT_FROM_EMAIL=SkillSwap AI <noreply@example.com>

STRIPE_PUBLIC_KEY=pk_test_xxx
STRIPE_SECRET_KEY=sk_test_xxx
STRIPE_WEBHOOK_SECRET=whsec_xxx

GEMINI_API_KEY=replace-me-if-ai-features-are-enabled
SENTRY_DSN=

USE_S3=False
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_STORAGE_BUCKET_NAME=
```

### Variable Reference

| Variable | Required | Used In | Notes |
| --- | --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | Recommended | Startup | Use `config.settings.local` or `config.settings.production` |
| `SECRET_KEY` | Required outside local | Django security | Local settings can fall back to a built-in dev secret |
| `DEBUG` | Optional | General behavior | Defaults to `False` in base settings |
| `ALLOWED_HOSTS` | Required in production | Django host validation | Comma-separated list |
| `CORS_ALLOWED_ORIGINS` | Required in production | Cross-origin API access | Comma-separated list |
| `CSRF_TRUSTED_ORIGINS` | Recommended in production | Django admin/forms over custom domains | Comma-separated list of full origins like `https://example.com` |
| `USE_SECURE_COOKIES` | Recommended in production | Session/CSRF cookie security | Set `True` behind HTTPS/reverse proxy, `False` for temporary direct `http://IP:8000` access |
| `SECURE_SSL_REDIRECT` | Optional in production | Force HTTPS | Enable only when SSL termination is configured |
| `USE_X_FORWARDED_HOST` | Optional in production | Reverse proxy host handling | Defaults to `True` |
| `DB_NAME` | Required in production | PostgreSQL | Local settings ignore this and use SQLite |
| `DB_USER` | Required in production | PostgreSQL | |
| `DB_PASSWORD` | Required in production | PostgreSQL | Production settings enforce this |
| `DB_HOST` | Required in production | PostgreSQL | |
| `DB_PORT` | Optional | PostgreSQL | Default `5432` |
| `REDIS_URL` | Recommended in base/production | Channels | Used by the channel layer |
| `REDIS_CACHE_URL` | Recommended in base/production | Cache | |
| `CELERY_BROKER_URL` | Recommended in base/production | Celery | |
| `CELERY_RESULT_BACKEND` | Recommended in base/production | Celery | |
| `GEMINI_API_KEY` | Optional but needed for AI features | AI services | Used by search, matchmaking, KYC, freelance helpers |
| `SENTRY_DSN` | Optional | Error monitoring | Enables Sentry if present |
| `EMAIL_BACKEND` | Optional | Email delivery | Local defaults to console backend |
| `EMAIL_HOST` | Optional | SMTP | |
| `EMAIL_PORT` | Optional | SMTP | Default `587` |
| `EMAIL_HOST_USER` | Optional | SMTP | Required for real email delivery |
| `EMAIL_HOST_PASSWORD` | Optional | SMTP | Required for real email delivery |
| `DEFAULT_FROM_EMAIL` | Optional | Email delivery | |
| `SEND_ACTIVATION_EMAIL` | Optional | Registration flow | Set `True` only when activation email delivery is fully configured |
| `SEND_CONFIRMATION_EMAIL` | Optional | Registration flow | Optional post-registration notification |
| `PASSWORD_CHANGED_EMAIL_CONFIRMATION` | Optional | Password security | Defaults to `True` |
| `STRIPE_PUBLIC_KEY` | Optional but needed for payments | Stripe | |
| `STRIPE_SECRET_KEY` | Optional but needed for payments | Stripe | |
| `STRIPE_WEBHOOK_SECRET` | Optional but needed for Stripe webhook validation | Stripe | |
| `USE_S3` | Optional | Media/static storage | Set to `True` to enable S3 mode |
| `AWS_ACCESS_KEY_ID` | Required when `USE_S3=True` | S3 storage | |
| `AWS_SECRET_ACCESS_KEY` | Required when `USE_S3=True` | S3 storage | |
| `AWS_STORAGE_BUCKET_NAME` | Required when `USE_S3=True` | S3 storage | |

## Settings Profiles

### `config.settings.local`

Use this for local development.

- `DEBUG=True`
- SQLite database
- in-memory channel layer
- local memory cache
- Celery eager mode
- console email backend
- permissive CORS

### `config.settings.base`

Use this for shared non-local behavior and CI-style checks.

- PostgreSQL by default
- Redis-backed channels and cache by default
- JWT auth and API settings
- Celery schedule definitions
- logging and integrations

### `config.settings.production`

Use this for deployed environments.

- secure cookies are configurable via env
- CORS and CSRF trusted origins are derived from deployment config
- reverse proxy aware security settings
- HSTS only when secure cookies are enabled

- `DEBUG=False`
- strict `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`
- secure cookies
- HSTS enabled
- optional S3 media/static configuration
- production logging

## Running Key Services Manually

### Django Development Server

```bash
python manage.py runserver
```

### Daphne ASGI Server

```bash
DJANGO_SETTINGS_MODULE=config.settings.local daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

### Celery Worker

```bash
DJANGO_SETTINGS_MODULE=config.settings.production celery -A config worker -l info
```

### Celery Beat

```bash
DJANGO_SETTINGS_MODULE=config.settings.production celery -A config beat -l info
```

## Authentication and Session Behavior

The backend uses JWT tokens and custom login views.

### Current Policy

- login field is email
- access token lifetime: 5 minutes
- refresh token lifetime: 1 day
- refresh token rotation: enabled
- blacklist after rotation: enabled
- logout endpoint blacklists the submitted refresh token

### Login Flow

1. Client calls `/api/v1/auth/jwt/create/`
2. If 2FA is disabled, backend returns `access` + `refresh`
3. If 2FA is enabled, backend returns a temporary challenge token
4. Client verifies the 2FA code through `/api/v1/auth/jwt/2fa/verify/`
5. Backend returns JWT tokens after successful verification

### Important Integration Note

Because refresh-token rotation is enabled, frontend clients must persist the latest `refresh` token returned from `/api/v1/auth/jwt/refresh/`. If they keep using an older rotated token, subsequent refresh attempts will fail.

## WebSocket Authentication

WebSocket connections are authenticated through the query string:

```text
ws://host/ws/notifications/?token=<access_token>
```

The same pattern applies to chat and call endpoints.

## Background Jobs and Scheduled Tasks

Celery Beat is configured for recurring platform jobs such as:

- subscription expiration checks
- user streak maintenance
- trust-score recalculation
- fraud detection
- inactive-token freezing
- old media cleanup

In local settings, Celery runs eagerly, so most task calls execute inline without separate worker infrastructure.

## AI-Backed Features

The backend contains AI-assisted flows that depend on `GEMINI_API_KEY`, including:

- search services
- barter matchmaking helpers
- KYC document analysis
- freelance assistance features

If `GEMINI_API_KEY` is missing, some AI features degrade gracefully while others may return configuration errors depending on the code path.

## Media and Static Files

### Local or Simple Deployment

- static files served from `staticfiles/`
- media files served from `media/`

### S3 Deployment

When `USE_S3=True`:

- media and static files can be served from AWS S3
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_STORAGE_BUCKET_NAME` must be set

## API Documentation

### Runtime Docs

- Swagger UI: `/api/docs/`
- ReDoc: `/api/redoc/`
- Schema endpoint: `/api/schema/`

### Committed Schema Snapshot

The repository also includes:

```text
schema.yml
```

Use it as a reference snapshot, but prefer runtime docs as the source of truth when the server is available.

## Testing and Verification

Useful validation commands:

```bash
python manage.py check
python manage.py test
python manage.py spectacular --validate --file /tmp/schema.yml
flake8 apps/ config/ --max-line-length=120 --exclude=migrations --count --statistics
```

### What CI Currently Checks

The GitHub Actions workflow verifies:

- flake8 linting
- Django system checks
- migration consistency
- backend test suite
- OpenAPI schema validation
- Docker image buildability

## Deployment Checklist

Before deploying, confirm:

- `SECRET_KEY` is set
- `ALLOWED_HOSTS` is correct
- `CORS_ALLOWED_ORIGINS` is correct
- PostgreSQL is reachable
- Redis is reachable
- `DJANGO_SETTINGS_MODULE=config.settings.production`
- migrations have been applied
- static/media strategy is chosen
- Stripe keys are set if payments are enabled
- `GEMINI_API_KEY` is set if AI features are expected
- `SENTRY_DSN` is set if monitoring is required

## Troubleshooting

### Server starts locally but production fails immediately

Check:

- `SECRET_KEY`
- `ALLOWED_HOSTS`
- `CORS_ALLOWED_ORIGINS`
- `DB_PASSWORD`
- `DJANGO_SETTINGS_MODULE`

Production settings explicitly require several of these values.

### Django admin returns 403 CSRF verification failed

This usually means the deployment mode and cookie security mode do not match.

Check:

- If you open admin with `http://<ip>:8000/admin/`, set `USE_SECURE_COOKIES=False`
- If you are behind HTTPS, set `USE_SECURE_COOKIES=True`
- If you are behind HTTPS and want forced redirects, set `SECURE_SSL_REDIRECT=True`
- Add your public admin/app origins to `CSRF_TRUSTED_ORIGINS`
- Make sure the reverse proxy sends `X-Forwarded-Proto: https`

Example:

```text
ALLOWED_HOSTS=13.50.109.251,api.example.com
CORS_ALLOWED_ORIGINS=https://app.example.com,https://api.example.com
CSRF_TRUSTED_ORIGINS=https://app.example.com,https://api.example.com
USE_SECURE_COOKIES=True
SECURE_SSL_REDIRECT=True
```

For temporary direct EC2/IP access without SSL:

```text
ALLOWED_HOSTS=13.50.109.251
CORS_ALLOWED_ORIGINS=http://13.50.109.251:5173
USE_SECURE_COOKIES=False
SECURE_SSL_REDIRECT=False
```

### Registration succeeds but new users cannot log in

Check:

- If `SEND_ACTIVATION_EMAIL=True`, users stay inactive until email activation is completed
- SMTP credentials must be valid if activation email is enabled
- If you want frictionless signup, set `SEND_ACTIVATION_EMAIL=False`

Example:

```text
SEND_ACTIVATION_EMAIL=False
SEND_CONFIRMATION_EMAIL=False
PASSWORD_CHANGED_EMAIL_CONFIRMATION=True
```

### WebSockets connect but user is anonymous

Check that the client passes:

```text
?token=<access_token>
```

Also confirm the access token has not expired.

### API works locally without Redis but production features fail

That is expected if you are using `config.settings.local`. Local settings replace Redis-dependent services with in-memory variants.

### Celery tasks do not run in Docker

Check:

- `celery_worker` service is running
- `celery_beat` service is running for scheduled jobs
- Redis broker URL is correct

### Stripe webhook verification fails

Check:

- `STRIPE_WEBHOOK_SECRET`
- raw request body forwarding
- Stripe signature header availability

## Related Files

- `config/settings/base.py`
- `config/settings/local.py`
- `config/settings/production.py`
- `config/asgi.py`
- `config/celery.py`
- `docker-compose.yaml`
- `Dockerfile`
- `schema.yml`

## Maintenance Rule

If you change environment variables, auth behavior, background services, routing, or deployment requirements, update this README in the same pull request. This document should stay operationally accurate, not just descriptive.
