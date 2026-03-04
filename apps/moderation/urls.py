from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import AdminDisputeViewSet, AdminKYCViewSet, AdminUserViewSet

router = SimpleRouter()
router.register(r'disputes', AdminDisputeViewSet, basename='admin-disputes')
router.register(r'kyc', AdminKYCViewSet, basename='admin-kyc')
router.register(r'users', AdminUserViewSet, basename='admin-users')

urlpatterns = [
    path('', include(router.urls)),
]