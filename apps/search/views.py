from rest_framework import generics, filters
from rest_framework.permissions import AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter
from django.db.models import Q, Count

from apps.users.models import User
from apps.freelance.models import Job
from apps.users.serializers import PublicUserSerializer
from apps.freelance.serializers import JobSerializer
from .services import VectorService
from apps.common.pagination import StandardResultsSetPagination


@extend_schema_view(
    list=extend_schema(
        tags=['6. QIDIRUV: Mentorlar va Frilanserlar'],
        parameters=[
            OpenApiParameter(name='search', description='Ism, Familiya, Bio bo\'yicha qidiruv'),
            OpenApiParameter(name='skills', description='Ko\'nikmalar bo\'yicha qidiruv (vergul bilan ajratilgan)'),
            OpenApiParameter(name='location', description='Joylashuv'),
            OpenApiParameter(name='availability', description='Mavjudlik jadvali'),
            OpenApiParameter(name='barter_rating__gte', description='Barter reytingi (dan)'),
            OpenApiParameter(name='freelance_rating__gte', description='Frilans reytingi (dan)'),
            OpenApiParameter(name='is_kyc_verified', description='KYC tasdiqlanganmi'),
        ]
    ),
)
class UserSearchAPIView(generics.ListAPIView):
    """
    Foydalanuvchilarni qidirish (Mentor yoki Frilanser).
    
    Filtrlar:
    - search: Ism, Familiya, Email, Bio (AI Vektor qidiruv bilan!)
    - skills: Ko'nikmalar bo'yicha qidiruv (masalan: "Python, Django, React")
    - location: Hudud
    - availability: Mavjudlik jadvali
    - barter_rating: Barter reytingi (masalan: 4.5 dan yuqori)
    - freelance_rating: Frilans reytingi
    """
    permission_classes = [AllowAny]
    serializer_class = PublicUserSerializer
    pagination_class = StandardResultsSetPagination
    filter_backends = [filters.SearchFilter, DjangoFilterBackend, filters.OrderingFilter]
    
    # Qidiruv maydonlari (Full-Text Search - zaxira varianti)
    search_fields = ['first_name', 'last_name', 'bio']
    
    # Aniq filtrlar
    filterset_fields = {
        'barter_rating': ['gte', 'lte'],
        'freelance_rating': ['gte', 'lte'],
        'is_kyc_verified': ['exact'],
    }
    
    ordering_fields = ['barter_rating', 'freelance_rating', 'date_joined']

    def get_queryset(self):
        queryset = User.objects.filter(is_active=True).prefetch_related('skill_tests', 'portfolio_projects').order_by('-barter_rating', '-date_joined')
        search_query = self.request.query_params.get('search', None)
        skills = self.request.query_params.get('skills', None)
        location = self.request.query_params.get('location', None)
        availability = self.request.query_params.get('availability', None)

        # Ko'nikmalar bo'yicha filtrlash
        if skills:
            skill_list = [s.strip().lower() for s in skills.split(',')]
            for skill in skill_list:
                queryset = queryset.filter(
                    Q(skills_offered__icontains=skill) |
                    Q(skills_wanted__icontains=skill) |
                    Q(bio__icontains=skill) |
                    Q(portfolio_projects__title__icontains=skill)
                ).distinct()

        # Joylashuv bo'yicha filtrlash
        if location:
            queryset = queryset.filter(
                Q(location__icontains=location) | 
                Q(bio__icontains=location)
            )

        # Mavjudlik bo'yicha filtrlash
        if availability:
            queryset = queryset.filter(availability__icontains=availability)

        # Agar qidiruv so'rovi bo'lsa va u uzun bo'lsa (AI kerak bo'lsa)
        if search_query and len(search_query) > 3:
            # 1. So'rovni vektorga aylantiramiz
            query_vector = VectorService.get_embedding(search_query)

            if query_vector:
                # 2. Barcha userlarni olib, o'xshashligini hisoblaymiz
                # DIQQAT: Bu MVP yechim. Katta bazada pgvector ishlatish SHART!
                users_with_scores = []
                for user in queryset:
                    if user.embedding:
                        score = VectorService.cosine_similarity(query_vector, user.embedding)
                        if score > 0.5: # 50% dan ortiq o'xshash bo'lsa
                            users_with_scores.append((user, score))
                
                # 3. Reyting bo'yicha saralaymiz
                users_with_scores.sort(key=lambda x: x[1], reverse=True)
                
                # Faqat user obyektlarini qaytaramiz
                return [item[0] for item in users_with_scores]

        return queryset


@extend_schema_view(
    list=extend_schema(tags=['6. QIDIRUV: Ishlar (Jobs)']),
)
class JobSearchAPIView(generics.ListAPIView):
    """
    Ishlarni qidirish (Freelance Jobs).
    Filtrlar:
    - search: Sarlavha, Tavsif, Kerakli ko'nikmalar
    - budget: Byudjet (min/max)
    - status: Ish holati (OPEN, IN_PROGRESS)
    """
    permission_classes = [AllowAny]
    queryset = Job.objects.filter(status='OPEN').select_related('client').annotate(
        proposals_count=Count('proposals')
    ).order_by('-created_at') # Faqat ochiq ishlarni ko'rsatamiz
    serializer_class = JobSerializer
    pagination_class = StandardResultsSetPagination
    filter_backends = [filters.SearchFilter, DjangoFilterBackend, filters.OrderingFilter]
    
    search_fields = ['title', 'description', 'required_skills']
    
    filterset_fields = {
        'budget': ['gte', 'lte'],
        'deadline': ['gte', 'lte'],
        'status': ['exact'],
    }
    
    ordering_fields = ['budget', 'created_at', 'deadline']
