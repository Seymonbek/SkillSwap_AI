from django.contrib.auth import get_user_model
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_cookie
from rest_framework.exceptions import ValidationError
from django.http import HttpResponse

from .filters import UserFilter
from .models import Review, SkillTest, PortfolioProject
from .serializers import ReviewSerializer, UserSerializer, TwoFactorSetupSerializer, TwoFactorVerifySerializer, SkillTestSerializer, PortfolioProjectSerializer
from .services import TwoFactorService, UserDataService # 🔥 YANGI
from apps.common.throttling import SensitiveScopeThrottle
from apps.moderation.services import FraudDetectionService

User = get_user_model()


class MentorFreelancerViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Saytdagi barcha foydalanuvchilarni (Mentor/Frilanser) izlash va filtrlash uchun.
    GET /api/v1/users/search/
    """
    queryset = User.objects.filter(is_active=True)
    serializer_class = UserSerializer
    permission_classes = [AllowAny]  # Qidiruv hamma uchun ochiq bo'lishi kerak

    # Filtr dvigatellarini yoqamiz
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]

    # 1. Custom Filtrlar (Reyting, Premium, KYC)
    filterset_class = UserFilter

    # 2. Qidiruv (Matn bo'yicha: Ism, Familiya, Bio)
    search_fields = ['first_name', 'last_name', 'bio', 'email']

    # 3. Tartiblash (Reytingi eng balandlar oldin chiqadi)
    ordering_fields = ['barter_rating', 'freelance_rating', 'streak_days', 'date_joined']
    ordering = ['-barter_rating']  # Default holatda eng zo'rlari tepada

    # 🔥 KESHLASH (15 daqiqa)
    # Qidiruv natijalari tez-tez o'zgarmaydi, shuning uchun keshlaymiz.
    @method_decorator(cache_page(60 * 15))
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
    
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
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def perform_create(self, serializer):
        reviewer = self.request.user
        receiver = serializer.validated_data['receiver']

        # 🔥 ANTI-FRAUD TEKSHIRUVI
        is_fraud, reason = FraudDetectionService.check_collusion(reviewer, receiver)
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
        return Response({'qr_code_url': qr_url})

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
            return Response({"message": "2FA muvaffaqiyatli yoqildi!"})
        
        return Response({"error": "Kod noto'g'ri."}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(summary="3. 2FA ni o'chirish")
    @action(detail=False, methods=['post'])
    def disable_2fa(self, request):
        user = request.user
        user.is_two_factor_enabled = False
        user.two_factor_secret = None
        user.save()
        return Response({"message": "2FA o'chirildi."})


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