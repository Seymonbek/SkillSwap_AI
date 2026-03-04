from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import BarterSessionViewSet, MentorshipRequestViewSet

router = SimpleRouter()
router.register(r'sessions', BarterSessionViewSet, basename='session')
router.register(r'mentorship', MentorshipRequestViewSet, basename='mentorship')

urlpatterns = [
    path('', include(router.urls)),
]