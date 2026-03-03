from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ReviewViewSet, MentorFreelancerViewSet

router = DefaultRouter()
router.register(r'reviews', ReviewViewSet, basename='review')
router.register(r'search', MentorFreelancerViewSet, basename='user-search')


urlpatterns = [
    path('', include(router.urls)),
]