from django.urls import path
from .views import UserSearchAPIView, JobSearchAPIView

urlpatterns = [
    path('users/', UserSearchAPIView.as_view(), name='user-search'),
    path('jobs/', JobSearchAPIView.as_view(), name='job-search'),
]