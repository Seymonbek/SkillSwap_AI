from __future__ import absolute_import, unicode_literals 
import os
from celery import Celery

# Django sozlamalarini standart qilib belgilaymiz
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.base')

app = Celery('config')

# Sozlamalarni settings.py dan oladi (CELERY_ bilan boshlanadiganlarini)
app.config_from_object('django.conf:settings', namespace='CELERY')

# Barcha applar ichidagi tasks.py fayllarini avtomat topadi
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')