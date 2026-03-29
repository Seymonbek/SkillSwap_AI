from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, permissions, status, parsers
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import ValidationError
from django.http import HttpResponse
from rest_framework_simplejwt.tokens import RefreshToken
from django.core import signing
from django.core.cache import cache

from .filters import UserFilter
from .models import Review, SkillTest, PortfolioProject, KYC
from .serializers import (
    ReviewSerializer, UserSerializer, TwoFactorSetupSerializer,
    TwoFactorVerifySerializer, SkillTestSerializer, PortfolioProjectSerializer,
    KYCSerializer, KYCSubmitSerializer, JWTLoginSerializer,
    TwoFactorLoginVerifySerializer, JWTTokenPairSerializer,
    JWTTwoFactorChallengeSerializer, PublicUserSerializer, LogoutSerializer
)
from .services import TwoFactorService, UserDataService
from .kyc_service import KYCVerificationService
from apps.common.throttling import SensitiveScopeThrottle, AuthScopeThrottle
from apps.moderation.services import FraudDetectionService
from apps.common.models import AuditLog
from apps.common.pagination import StandardResultsSetPagination

User = get_user_model()
SEARCH_CACHE_VERSION_KEY = 'users:search_version'


def _write_auth_audit_log(request, action, actor=None, target_id=None, details=None):
    AuditLog.objects.create(
        actor=actor,
        action=action,
        target_model='User',
        target_id=str(target_id) if target_id else None,
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT'),
        details={
            **(details or {}),
            'request_id': getattr(request, 'request_id', None),
        },
    )


def _request_meta(request):
    return {
        'ip_address': request.META.get('REMOTE_ADDR'),
        'user_agent': request.META.get('HTTP_USER_AGENT'),
    }


def _request_details(request, **extra):
    return {
        **extra,
        'request_id': getattr(request, 'request_id', None),
    }


class JWTLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopeThrottle]

    @extend_schema(
        summary="JWT login (2FA qo'llab-quvvatlanadi)",
        request=JWTLoginSerializer,
        responses={200: JWTTokenPairSerializer, 202: JWTTwoFactorChallengeSerializer},
        tags=['7. XAVFSIZLIK: Auth'],
    )
    def post(self, request):
        serializer = JWTLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = authenticate(request=request, username=email, password=password)
        if user is None:
            inactive_user = User.objects.filter(email__iexact=email, is_active=False).only('id', 'email').first()
            if inactive_user is not None:
                _write_auth_audit_log(
                    request,
                    action='LOGIN',
                    actor=inactive_user,
                    target_id=inactive_user.id,
                    details={'email': email, 'status': 'inactive_user'},
                )
                return Response(
                    {"detail": "Akkaunt faollashtirilmagan yoki bloklangan."},
                    status=status.HTTP_403_FORBIDDEN
                )

            _write_auth_audit_log(
                request,
                action='LOGIN',
                details={'email': email, 'status': 'failed_credentials'},
            )
            return Response(
                {"detail": "Email yoki parol noto'g'ri."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not user.is_active:
            _write_auth_audit_log(
                request,
                action='LOGIN',
                actor=user,
                target_id=user.id,
                details={'status': 'inactive_user'},
            )
            return Response(
                {"detail": "Akkaunt faollashtirilmagan yoki bloklangan."},
                status=status.HTTP_403_FORBIDDEN
            )

        if user.is_two_factor_enabled:
            temp_token = TwoFactorService.generate_login_challenge(user)
            _write_auth_audit_log(
                request,
                action='LOGIN',
                actor=user,
                target_id=user.id,
                details={'status': '2fa_required'},
            )
            return Response({
                "requires_2fa": True,
                "temp_token": temp_token,
            }, status=status.HTTP_202_ACCEPTED)

        refresh = RefreshToken.for_user(user)
        _write_auth_audit_log(
            request,
            action='LOGIN',
            actor=user,
            target_id=user.id,
            details={'status': 'success'},
        )
        return Response({
            "requires_2fa": False,
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        })


class JWTLoginTwoFactorVerifyView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [SensitiveScopeThrottle]

    @extend_schema(
        summary="2FA login tasdig'i va JWT olish",
        request=TwoFactorLoginVerifySerializer,
        responses={200: JWTTokenPairSerializer},
        tags=['7. XAVFSIZLIK: Auth'],
    )
    def post(self, request):
        serializer = TwoFactorLoginVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user_id = TwoFactorService.resolve_login_challenge(
                serializer.validated_data["temp_token"]
            )
        except signing.SignatureExpired:
            _write_auth_audit_log(
                request,
                action='LOGIN',
                details={'status': '2fa_expired'},
            )
            return Response(
                {"detail": "2FA challenge token muddati tugagan. Qayta login qiling."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except signing.BadSignature:
            _write_auth_audit_log(
                request,
                action='LOGIN',
                details={'status': '2fa_bad_signature'},
            )
            return Response(
                {"detail": "2FA challenge token yaroqsiz."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(id=user_id, is_active=True)
        except User.DoesNotExist:
            return Response(
                {"detail": "Foydalanuvchi topilmadi."},
                status=status.HTTP_404_NOT_FOUND
            )

        if not user.is_two_factor_enabled or not user.two_factor_secret:
            _write_auth_audit_log(
                request,
                action='LOGIN',
                actor=user,
                target_id=user.id,
                details={'status': '2fa_not_enabled'},
            )
            return Response(
                {"detail": "Bu foydalanuvchi uchun 2FA yoqilmagan."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not TwoFactorService.verify_code(user.two_factor_secret, serializer.validated_data["code"]):
            _write_auth_audit_log(
                request,
                action='LOGIN',
                actor=user,
                target_id=user.id,
                details={'status': '2fa_invalid_code'},
            )
            return Response(
                {"detail": "2FA kodi noto'g'ri."},
                status=status.HTTP_400_BAD_REQUEST
            )

        refresh = RefreshToken.for_user(user)
        _write_auth_audit_log(
            request,
            action='LOGIN',
            actor=user,
            target_id=user.id,
            details={'status': '2fa_success'},
        )
        return Response({
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        })


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [SensitiveScopeThrottle]

    @extend_schema(
        summary="Logout va refresh tokenni blacklist qilish",
        request=LogoutSerializer,
        responses={204: None},
        tags=['7. XAVFSIZLIK: Auth'],
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        refresh_token = serializer.validated_data['refresh']
        token = RefreshToken(refresh_token)
        token.blacklist()

        AuditLog.objects.create(
            actor=request.user,
            action='LOGOUT',
            target_model='User',
            target_id=str(request.user.id),
            details=_request_details(request, event='logout'),
            **_request_meta(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MentorFreelancerViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Saytdagi barcha foydalanuvchilarni (Mentor/Frilanser) izlash va filtrlash uchun.
    GET /api/v1/users/search/
    """
    queryset = User.objects.filter(is_active=True).prefetch_related('skill_tests', 'portfolio_projects').order_by('-barter_rating', '-date_joined')
    serializer_class = PublicUserSerializer
    permission_classes = [AllowAny]  # Qidiruv hamma uchun ochiq bo'lishi kerak
    pagination_class = StandardResultsSetPagination

    # Filtr dvigatellarini yoqamiz
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]

    # 1. Custom Filtrlar (Reyting, Premium, KYC)
    filterset_class = UserFilter

    # 2. Qidiruv (Matn bo'yicha: Ism, Familiya, Bio)
    search_fields = ['first_name', 'last_name', 'bio']

    # 3. Tartiblash (Reytingi eng balandlar oldin chiqadi)
    ordering_fields = ['barter_rating', 'freelance_rating', 'streak_days', 'date_joined']
    ordering = ['-barter_rating']  # Default holatda eng zo'rlari tepada

    def list(self, request, *args, **kwargs):
        version = cache.get(SEARCH_CACHE_VERSION_KEY, 1)
        params = request.query_params.urlencode()
        cache_key = f"users:search:list:v{version}:{params}"
        cached_payload = cache.get(cache_key)
        if cached_payload is not None:
            return Response(cached_payload)

        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated = self.get_paginated_response(serializer.data)
            cache.set(cache_key, paginated.data, 60 * 15)
            return paginated

        serializer = self.get_serializer(queryset, many=True)
        cache.set(cache_key, serializer.data, 60 * 15)
        return Response(serializer.data)
    
    @extend_schema(summary="Mening ma'lumotlarimni yuklash (GDPR)")
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def export_data(self, request):
        """
        Foydalanuvchining barcha ma'lumotlarini JSON fayl qilib beradi.
        """
        json_data = UserDataService.export_user_data(request.user)
        response = HttpResponse(json_data, content_type='application/json')
        response['Content-Disposition'] = f'attachment; filename="user_data_{request.user.id}.json"'
        return response


@extend_schema_view(
    list=extend_schema(tags=['6. REPUTATSIYA: Izohlar va Baholar']),
    create=extend_schema(tags=['6. REPUTATSIYA: Izohlar va Baholar']),
    retrieve=extend_schema(tags=['6. REPUTATSIYA: Izohlar va Baholar']),
    update=extend_schema(tags=['6. REPUTATSIYA: Izohlar va Baholar']),
    destroy=extend_schema(tags=['6. REPUTATSIYA: Izohlar va Baholar']),
)
class ReviewViewSet(viewsets.ModelViewSet):
    """
    Sharh qoldirish va o'qish.
    """
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['receiver', 'reviewer', 'review_type', 'session', 'contract']
    ordering_fields = ['created_at', 'rating']
    ordering = ['-created_at']

    def get_queryset(self):
        return Review.objects.select_related('reviewer', 'receiver').all()

    def perform_create(self, serializer):
        reviewer = self.request.user
        receiver = serializer.validated_data['receiver']
        session = serializer.validated_data.get('session')
        contract = serializer.validated_data.get('contract')

        # 🔥 ANTI-FRAUD TEKSHIRUVI
        is_fraud, reason = FraudDetectionService.check_collusion(
            reviewer,
            receiver,
            session=session,
            contract=contract,
        )
        if is_fraud:
            raise ValidationError(f"Reyting qabul qilinmadi: {reason}")

        # Reviewer avtomatik ravishda hozirgi user bo'ladi
        serializer.save(reviewer=reviewer)


@extend_schema_view(
    enable_2fa_setup=extend_schema(tags=['7. XAVFSIZLIK: 2FA (Ikki Bosqichli Himoya)']),
    enable_2fa_confirm=extend_schema(tags=['7. XAVFSIZLIK: 2FA (Ikki Bosqichli Himoya)']),
    disable_2fa=extend_schema(tags=['7. XAVFSIZLIK: 2FA (Ikki Bosqichli Himoya)']),
)
class TwoFactorAuthViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]
    throttle_classes = [SensitiveScopeThrottle]
    serializer_class = TwoFactorSetupSerializer

    @extend_schema(summary="1. 2FA ni yoqish uchun QR kod olish")
    @action(detail=False, methods=['post'])
    def enable_2fa_setup(self, request):
        user = request.user
        secret = TwoFactorService.generate_secret()
        
        # Vaqtinchalik saqlab turamiz, tasdiqlanmaguncha
        request.session['2fa_secret_temp'] = secret
        
        qr_url = TwoFactorService.get_provisioning_uri(user, secret)
        return Response({
            'qr_code': qr_url,
            'qr_code_url': qr_url,
            'secret': secret,
        })

    @extend_schema(summary="2. QR kodni skanerlab, kodni tasdiqlash", request=TwoFactorVerifySerializer)
    @action(detail=False, methods=['post'])
    def enable_2fa_confirm(self, request):
        user = request.user
        secret = request.session.get('2fa_secret_temp')
        
        if not secret:
            return Response({"error": "Avval QR kod oling."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = TwoFactorVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data['code']

        if TwoFactorService.verify_code(secret, code):
            user.two_factor_secret = secret
            user.is_two_factor_enabled = True
            user.save()
            del request.session['2fa_secret_temp']
            AuditLog.objects.create(
                actor=user,
                action='SENSITIVE',
                target_model='User',
                target_id=str(user.id),
                details=_request_details(request, event='2fa_enabled'),
                **_request_meta(request),
            )
            return Response({
                "message": "2FA muvaffaqiyatli yoqildi!",
                "is_two_factor_enabled": True,
            })
        
        return Response({"error": "Kod noto'g'ri."}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(summary="3. 2FA ni o'chirish")
    @action(detail=False, methods=['post'])
    def disable_2fa(self, request):
        user = request.user
        user.is_two_factor_enabled = False
        user.two_factor_secret = None
        user.save()
        AuditLog.objects.create(
            actor=user,
            action='SENSITIVE',
            target_model='User',
            target_id=str(user.id),
            details=_request_details(request, event='2fa_disabled'),
            **_request_meta(request),
        )
        return Response({
            "message": "2FA o'chirildi.",
            "is_two_factor_enabled": False,
        })


@extend_schema_view(
    list=extend_schema(tags=['8. KARERA: Skill Testlar']),
    create=extend_schema(tags=['8. KARERA: Skill Testlar']),
)
class SkillTestViewSet(viewsets.ModelViewSet):
    """
    Foydalanuvchi o'z bilimini tasdiqlash uchun test topshiradi.
    """
    serializer_class = SkillTestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return SkillTest.objects.none()
        return SkillTest.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Hozircha "Mock" (soxta) natija yozamiz.
        # Kelajakda bu yerda AI savol beradi va javobni tekshiradi.
        import random
        score = random.randint(50, 100)
        passed = score >= 70
        serializer.save(user=self.request.user, score=score, passed=passed)


@extend_schema_view(
    list=extend_schema(tags=['8. KARERA: Portfolio']),
    create=extend_schema(tags=['8. KARERA: Portfolio']),
)
class PortfolioProjectViewSet(viewsets.ModelViewSet):
    """
    Foydalanuvchi o'z loyihalarini (GitHub, Behance) qo'shadi.
    AI ularni tekshirib, baho beradi.
    """
    serializer_class = PortfolioProjectSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return PortfolioProject.objects.none()
        return PortfolioProject.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # AI tekshiruvi (Mock)
        # Kelajakda bu yerda AIResumeService.analyze_project(url) chaqiriladi
        serializer.save(user=self.request.user, is_verified=True, ai_score=90, ai_feedback="Ajoyib loyiha! Kod sifati yuqori.")


class KYCViewSet(viewsets.GenericViewSet):
    """
    KYC (Know Your Customer) — Shaxsni tasdiqlash.
    Foydalanuvchi hujjat va selfie yuklaydi, AI avtomatik tekshiradi.
    """
    serializer_class = KYCSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return KYC.objects.none()
        return KYC.objects.filter(user=self.request.user)

    @extend_schema(
        summary="KYC holatini tekshirish",
        responses={200: KYCSerializer},
        tags=['10. KYC: Shaxs Tasdiqlash']
    )
    @action(detail=False, methods=['get'], url_path='status')
    def kyc_status(self, request):
        """Foydalanuvchining KYC holati (PENDING, APPROVED, REJECTED)"""
        try:
            kyc = KYC.objects.get(user=request.user)
            return Response(KYCSerializer(kyc).data)
        except KYC.DoesNotExist:
            return Response(
                {"status": "NOT_SUBMITTED", "message": "Hali hujjat yuklanmagan."},
                status=status.HTTP_200_OK
            )

    @extend_schema(
        summary="KYC hujjat va selfie yuklash (AI avtomatik tekshiradi)",
        request=KYCSubmitSerializer,
        responses={201: KYCSerializer},
        tags=['10. KYC: Shaxs Tasdiqlash']
    )
    @action(detail=False, methods=['post'], url_path='submit')
    def submit_kyc(self, request):
        """
        Hujjat rasmi + Selfie yuklash.
        AI avtomatik tekshirib, APPROVED yoki REJECTED qaytaradi.
        """
        # Allaqachon tasdiqlangan bo'lsa, qayta yuklash mumkin emas
        if request.user.is_kyc_verified:
            return Response(
                {"error": "Sizning shaxsingiz allaqachon tasdiqlangan."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = KYCSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Eski KYC bormi? (Qayta yuklash holati uchun)
        kyc, created = KYC.objects.update_or_create(
            user=request.user,
            defaults={
                'document_photo': serializer.validated_data['document_photo'],
                'selfie_photo': serializer.validated_data['selfie_photo'],
                'status': 'PENDING',
                'rejection_reason': None
            }
        )

        # AI tekshiruv
        kyc = KYCVerificationService.process_kyc(kyc)

        return Response(
            KYCSerializer(kyc).data,
            status=status.HTTP_201_CREATED
        )
