#!/bin/sh
set -eu

python manage.py migrate --noinput --settings=config.settings.production
exec daphne -b 0.0.0.0 -p 8000 config.asgi:application
