import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.local')
django.setup()

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from .middleware import TokenAuthMiddleware

# 1. Routinglarni import qilamiz
import apps.chat.routing
import apps.notifications.routing  # <--- YANGI QO'SHILDI

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": TokenAuthMiddleware(
        URLRouter(
            # 2. Ikkala ro'yxatni birlashtiramiz (Chat + Notifications)
            apps.chat.routing.websocket_urlpatterns +
            apps.notifications.routing.websocket_urlpatterns
        )
    ),
})
