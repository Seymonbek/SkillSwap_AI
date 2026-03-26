from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import PlatformSettingsViewSet, LivenessCheckView, ReadinessCheckView, MetricsView

router = SimpleRouter()
router.register(r'settings', PlatformSettingsViewSet, basename='settings')

urlpatterns = [
    path('health/live/', LivenessCheckView.as_view(), name='health-live'),
    path('health/ready/', ReadinessCheckView.as_view(), name='health-ready'),
    path('metrics/', MetricsView.as_view(), name='metrics'),
    path('', include(router.urls)),
]
