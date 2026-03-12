from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import (
    ReviewViewSet, MentorFreelancerViewSet, TwoFactorAuthViewSet,
    SkillTestViewSet, PortfolioProjectViewSet, KYCViewSet
)

router = SimpleRouter()
router.register(r'reviews', ReviewViewSet, basename='review')
router.register(r'search', MentorFreelancerViewSet, basename='user-search')
router.register(r'2fa', TwoFactorAuthViewSet, basename='2fa')
router.register(r'skill-tests', SkillTestViewSet, basename='skill-test')
router.register(r'portfolio', PortfolioProjectViewSet, basename='portfolio')
router.register(r'kyc', KYCViewSet, basename='kyc')

urlpatterns = [
    path('', include(router.urls)),
]