from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import PlatformSettingsViewSet

router = SimpleRouter()
router.register(r'settings', PlatformSettingsViewSet, basename='settings')

urlpatterns = [
    path('', include(router.urls)),
]