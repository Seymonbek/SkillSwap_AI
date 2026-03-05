from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import (
    JobViewSet, ProposalViewSet, ContractViewSet, MilestoneViewSet,
    GenerateScopeAPIView, GenerateAndSaveScopeAPIView, ResumeAnalyzerAPIView,
    WorkSubmissionViewSet
)

router = SimpleRouter()
router.register(r'jobs', JobViewSet, basename='job')
router.register(r'proposals', ProposalViewSet, basename='proposal')
router.register(r'contracts', ContractViewSet, basename='contract')
router.register(r'milestones', MilestoneViewSet, basename='milestone')
router.register(r'submissions', WorkSubmissionViewSet, basename='submission')


urlpatterns = [
    path('ai/generate-scope/', GenerateScopeAPIView.as_view(), name='ai-generate-scope'),
    path('ai/generate-and-save/', GenerateAndSaveScopeAPIView.as_view(), name='ai-generate-and-save'),
    path('ai/resume-analyzer/', ResumeAnalyzerAPIView.as_view(), name='ai-resume-analyzer'),
    path('', include(router.urls)),
]