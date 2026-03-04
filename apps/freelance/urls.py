from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import JobViewSet, ProposalViewSet, ContractViewSet, MilestoneViewSet, GenerateScopeAPIView

router = SimpleRouter()
router.register(r'jobs', JobViewSet)
router.register(r'proposals', ProposalViewSet, basename='proposal')
router.register(r'contracts', ContractViewSet, basename='contract')
router.register(r'milestones', MilestoneViewSet, basename='milestone')


urlpatterns = [
    path('ai/generate-scope/', GenerateScopeAPIView.as_view(), name='ai-generate-scope'),
    path('', include(router.urls)),
]