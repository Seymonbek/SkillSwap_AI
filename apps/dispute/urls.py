from django.urls import path
from .views import CreateDisputeAPIView, AdminResolveDisputeAPIView

urlpatterns = [
    path('create/', CreateDisputeAPIView.as_view(), name='create-dispute'),
    path('resolve/', AdminResolveDisputeAPIView.as_view(), name='admin-resolve-dispute'),
]