from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import JobViewSet, ProposalViewSet, ContractViewSet, MilestoneViewSet, GenerateScopeAPIView

router = DefaultRouter()
router.register(r'jobs', JobViewSet)
router.register(r'proposals', ProposalViewSet, basename='proposal')
router.register(r'contracts', ContractViewSet, basename='contract')
router.register(r'milestones', MilestoneViewSet, basename='milestone')


urlpatterns = [
    path('', include(router.urls)),
    path('ai/generate-scope/', GenerateScopeAPIView.as_view(), name='ai-generate-scope'),

]