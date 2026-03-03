from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CategoryViewSet, UserSkillViewSet, BarterSessionViewSet

router = DefaultRouter()
router.register(r'category', CategoryViewSet)
router.register(r'user-skill', UserSkillViewSet, basename='user-skill')
router.register(r'sessions', BarterSessionViewSet, basename='barter-session')

urlpatterns = [
    path('', include(router.urls)),
]