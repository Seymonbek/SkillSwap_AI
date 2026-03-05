from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view

from apps.dispute.models import Dispute
from apps.dispute.services import DisputeResolutionService
from apps.users.models import KYC, User
from .serializers import (
    AdminDisputeSerializer, AdminKYCSerializer, AdminUserSerializer,
    AnalyticsRevenueSerializer, AnalyticsTokenSerializer, AnalyticsPlatformStatsSerializer,
)
from .analytics import AnalyticsService


@extend_schema_view(
    list=extend_schema(tags=['5. MODERATSIYA: Nizolar (Disputes)']),
    retrieve=extend_schema(tags=['5. MODERATSIYA: Nizolar (Disputes)']),
)
class AdminDisputeViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Adminlar uchun nizolarni ko'rish va hal qilish paneli.
    """
    queryset = Dispute.objects.all().order_by('-created_at')
    serializer_class = AdminDisputeSerializer
    permission_classes = [permissions.IsAdminUser]

    @extend_schema(summary="Nizoni hal qilish (Pulni tarqatish)", tags=['5. MODERATSIYA: Nizolar (Disputes)'])
    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        dispute = self.get_object()
        
        # Serializer orqali validatsiya qilamiz
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        resolution_type = serializer.validated_data.get('resolution_type')
        refund_amount = serializer.validated_data.get('refund_amount')
        release_amount = serializer.validated_data.get('release_amount')
        admin_comment = serializer.validated_data.get('admin_comment')

        try:
            # Biz yozgan xavfsiz servisni chaqiramiz
            DisputeResolutionService.resolve_dispute(
                dispute_id=dispute.id,
                resolution_type=resolution_type,
                refund_amount=refund_amount,
                release_amount=release_amount
            )
            
            # Admin izohini saqlab qo'yamiz
            if admin_comment:
                dispute.admin_comment = admin_comment
                dispute.save()

            return Response({"message": "Nizo muvaffaqiyatli hal qilindi!"})
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


@extend_schema_view(
    list=extend_schema(tags=['5. MODERATSIYA: KYC (Hujjatlar)']),
    retrieve=extend_schema(tags=['5. MODERATSIYA: KYC (Hujjatlar)']),
)
class AdminKYCViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Adminlar uchun foydalanuvchi hujjatlarini tasdiqlash paneli.
    """
    queryset = KYC.objects.all().order_by('-created_at')
    serializer_class = AdminKYCSerializer
    permission_classes = [permissions.IsAdminUser]

    @extend_schema(summary="Hujjatni tasdiqlash yoki rad etish", tags=['5. MODERATSIYA: KYC (Hujjatlar)'])
    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):
        kyc = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action_type = serializer.validated_data.get('action')
        rejection_reason = serializer.validated_data.get('rejection_reason')

        if action_type == 'APPROVE':
            kyc.status = 'APPROVED'
            kyc.user.is_kyc_verified = True
            kyc.user.save()
            kyc.save()
            return Response({"message": "Foydalanuvchi tasdiqlandi!"})
        
        elif action_type == 'REJECT':
            kyc.status = 'REJECTED'
            kyc.rejection_reason = rejection_reason
            kyc.user.is_kyc_verified = False
            kyc.user.save()
            kyc.save()
            return Response({"message": "Hujjat rad etildi."})

        return Response({"error": "Noto'g'ri amal"}, status=status.HTTP_400_BAD_REQUEST)


@extend_schema_view(
    list=extend_schema(tags=['5. MODERATSIYA: Foydalanuvchilar (Users)']),
    retrieve=extend_schema(tags=['5. MODERATSIYA: Foydalanuvchilar (Users)']),
)
class AdminUserViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Adminlar uchun foydalanuvchilarni boshqarish (Ban qilish).
    """
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = AdminUserSerializer
    permission_classes = [permissions.IsAdminUser]

    @extend_schema(summary="Foydalanuvchini bloklash (Ban)", tags=['5. MODERATSIYA: Foydalanuvchilar (Users)'])
    @action(detail=True, methods=['post'])
    def ban(self, request, pk=None):
        user = self.get_object()
        # Agar allaqachon ban bo'lsa, ochamiz (toggle)
        if not user.is_active:
            user.is_active = True
            msg = "Foydalanuvchi blokdan chiqarildi."
        else:
            user.is_active = False
            msg = "Foydalanuvchi bloklandi."
        
        user.save()
        return Response({"message": msg})


class AdminAnalyticsViewSet(viewsets.ViewSet):
    """
    🔥 Admin Dashboard — Moliyaviy hisobotlar va platforma statistikasi.
    """
    permission_classes = [permissions.IsAdminUser]

    @extend_schema(
        summary="Kunlik tushum hisoboti",
        tags=['5. MODERATSIYA: Analitika (Analytics)'],
        responses={200: AnalyticsRevenueSerializer(many=True)},
    )
    @action(detail=False, methods=['get'], url_path='revenue')
    def revenue(self, request):
        days = int(request.query_params.get('days', 30))
        data = AnalyticsService.get_daily_revenue(days=days)
        return Response(data)

    @extend_schema(
        summary="Token aylanmasi statistikasi",
        tags=['5. MODERATSIYA: Analitika (Analytics)'],
        responses={200: AnalyticsTokenSerializer},
    )
    @action(detail=False, methods=['get'], url_path='tokens')
    def token_circulation(self, request):
        data = AnalyticsService.get_token_circulation()
        return Response(data)

    @extend_schema(
        summary="Platforma statistikasi",
        tags=['5. MODERATSIYA: Analitika (Analytics)'],
        responses={200: AnalyticsPlatformStatsSerializer},
    )
    @action(detail=False, methods=['get'], url_path='stats')
    def platform_stats(self, request):
        data = AnalyticsService.get_platform_stats()
        return Response(data)