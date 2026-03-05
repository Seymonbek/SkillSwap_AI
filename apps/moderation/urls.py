from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import AdminDisputeViewSet, AdminKYCViewSet, AdminUserViewSet, AdminAnalyticsViewSet

router = SimpleRouter()
router.register(r'disputes', AdminDisputeViewSet, basename='admin-disputes')
router.register(r'kyc', AdminKYCViewSet, basename='admin-kyc')
router.register(r'users', AdminUserViewSet, basename='admin-users')

urlpatterns = [
    path('', include(router.urls)),
    # Analytics endpoints (ViewSet with only custom actions)
    path('analytics/revenue/', AdminAnalyticsViewSet.as_view({'get': 'revenue'}), name='admin-analytics-revenue'),
    path('analytics/tokens/', AdminAnalyticsViewSet.as_view({'get': 'token_circulation'}), name='admin-analytics-tokens'),
    path('analytics/stats/', AdminAnalyticsViewSet.as_view({'get': 'platform_stats'}), name='admin-analytics-stats'),
]