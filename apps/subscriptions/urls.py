from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import SubscriptionViewSet

router = SimpleRouter()
router.register(r'', SubscriptionViewSet, basename='subscriptions')

urlpatterns = [
    path('', include(router.urls)),
]