from django.contrib.auth import get_user_model
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, permissions
from drf_spectacular.utils import extend_schema_view, extend_schema
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import AllowAny

from .filters import UserFilter
from .models import Review
from .serializers import ReviewSerializer, UserSerializer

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
        # Reviewer avtomatik ravishda hozirgi user bo'ladi
        serializer.save(reviewer=self.request.user)