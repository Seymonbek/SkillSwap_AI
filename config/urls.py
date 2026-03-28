from django.conf import settings
from django.contrib import admin
from django.http import Http404
from django.views.static import serve
from django.urls import path, include
from django.urls import re_path
from django.views.generic import RedirectView  # Shuni qo'shish kerak
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from apps.users.views import JWTLoginView, JWTLoginTwoFactorVerifyView, LogoutView


def media_serve(request, path):
    if getattr(settings, 'USE_S3', False):
        raise Http404()
    return serve(request, path, document_root=settings.MEDIA_ROOT)

urlpatterns = [
    # Saytga kirganda (bo'sh path) to'g'ridan-to'g'ri docs'ga yuborish
    path('', RedirectView.as_view(url='api/docs/', permanent=False)),

    path('admin/', admin.site.urls),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),

    path('api/v1/users/', include('apps.users.urls')),
    path('api/v1/barter/', include('apps.barter.urls')),
    path('api/v1/freelance/', include('apps.freelance.urls')),
    path('api/v1/chat/', include('apps.chat.urls')),
    path('api/v1/payments/', include('apps.payments.urls')),
    path('api/v1/subscriptions/', include('apps.subscriptions.urls')),
    path('api/v1/notifications/', include('apps.notifications.urls')),
    path('api/v1/dispute/', include('apps.dispute.urls')),
    path('api/v1/moderation/', include('apps.moderation.urls')),
    path('api/v1/search/', include('apps.search.urls')),
    path('api/v1/common/', include('apps.common.urls')), # 🔥 YANGI: Umumiy sozlamalar
    path('api/v1/auth/jwt/create/', JWTLoginView.as_view(), name='jwt-create'),
    path('api/v1/auth/jwt/2fa/verify/', JWTLoginTwoFactorVerifyView.as_view(), name='jwt-2fa-verify'),
    path('api/v1/auth/logout/', LogoutView.as_view(), name='auth-logout'),

    path('api/v1/auth/', include('djoser.urls')),
    path('api/v1/auth/', include('djoser.urls.jwt')),
]

urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', media_serve),
]
