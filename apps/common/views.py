from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, extend_schema_view
from django.db import connections
from django.core.cache import cache
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model
from .models import PlatformSettings
from .serializers import (
    PlatformSettingsSerializer,
    LivenessResponseSerializer,
    ReadinessResponseSerializer,
    MetricsResponseSerializer,
)
from apps.freelance.models import Job, Contract
from apps.payments.models import PayoutRequest, PaymentTransaction

User = get_user_model()

@extend_schema_view(
    list=extend_schema(tags=['9. TIZIM: Sozlamalar']),
    retrieve=extend_schema(tags=['9. TIZIM: Sozlamalar']),
)
class PlatformSettingsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Tizim sozlamalarini (Komissiya, Narxlar) olish.
    """
    queryset = PlatformSettings.objects.all()
    serializer_class = PlatformSettingsSerializer
    permission_classes = [permissions.AllowAny] # Hamma ko'ra olsin

    def get_object(self):
        return PlatformSettings.load()

    def list(self, request, *args, **kwargs):
        settings_obj = self.get_object()
        serializer = self.get_serializer(settings_obj)
        return Response(serializer.data)


class LivenessCheckView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LivenessResponseSerializer

    @extend_schema(
        summary="Liveness probe",
        tags=['9. TIZIM: Sozlamalar'],
        responses={200: LivenessResponseSerializer},
    )
    def get(self, request):
        return Response({"status": "ok"}, status=status.HTTP_200_OK)


class ReadinessCheckView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = ReadinessResponseSerializer

    @extend_schema(
        summary="Readiness probe",
        tags=['9. TIZIM: Sozlamalar'],
        responses={200: ReadinessResponseSerializer, 503: ReadinessResponseSerializer},
    )
    def get(self, request):
        checks = {
            "database": False,
            "cache": False,
            "channel_layer": False,
        }

        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            checks["database"] = True
        except Exception:
            pass

        try:
            cache.set("healthcheck:ping", "pong", 5)
            checks["cache"] = cache.get("healthcheck:ping") == "pong"
        except Exception:
            pass

        try:
            channel_layer = get_channel_layer()
            checks["channel_layer"] = channel_layer is not None
        except Exception:
            pass

        is_ready = all(checks.values())
        return Response(
            {"status": "ok" if is_ready else "degraded", "checks": checks},
            status=status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class MetricsView(APIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = MetricsResponseSerializer

    @extend_schema(
        summary="Operational metrics",
        tags=['9. TIZIM: Sozlamalar'],
        responses={200: MetricsResponseSerializer},
    )
    def get(self, request):
        data = {
            "users_total": User.objects.count(),
            "jobs_open": Job.objects.filter(status='OPEN').count(),
            "contracts_active": Contract.objects.filter(status='ACTIVE').count(),
            "payouts_pending": PayoutRequest.objects.filter(status='PENDING').count(),
            "transactions_pending": PaymentTransaction.objects.filter(status='pending').count(),
        }
        return Response({"status": "ok", "metrics": data}, status=status.HTTP_200_OK)
