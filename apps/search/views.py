from rest_framework import generics, filters
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view
from django.db.models import Q

from apps.users.models import User
from apps.freelance.models import Job
from apps.users.serializers import UserSerializer
from apps.freelance.serializers import JobSerializer
from .services import VectorService

@extend_schema_view(
    list=extend_schema(tags=['6. QIDIRUV: Mentorlar va Frilanserlar']),
)
class UserSearchAPIView(generics.ListAPIView):
    """
    Foydalanuvchilarni qidirish (Mentor yoki Frilanser).
    Filtrlar:
    - search: Ism, Familiya, Email, Bio (AI Vektor qidiruv bilan!)
    - barter_rating: Barter reytingi (masalan: 4.5 dan yuqori)
    - freelance_rating: Frilans reytingi
    - location: Hudud (hozircha bio ichidan qidiradi)
    """
    serializer_class = UserSerializer
    filter_backends = [filters.SearchFilter, DjangoFilterBackend, filters.OrderingFilter]
    
    # Qidiruv maydonlari (Full-Text Search - zaxira varianti)
    search_fields = ['first_name', 'last_name', 'email', 'bio']
    
    # Aniq filtrlar
    filterset_fields = {
        'barter_rating': ['gte', 'lte'],
        'freelance_rating': ['gte', 'lte'],
        'is_kyc_verified': ['exact'],
    }
    
    ordering_fields = ['barter_rating', 'freelance_rating', 'date_joined']

    def get_queryset(self):
        queryset = User.objects.filter(is_active=True)
        search_query = self.request.query_params.get('search', None)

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
    queryset = Job.objects.filter(status='OPEN') # Faqat ochiq ishlarni ko'rsatamiz
    serializer_class = JobSerializer
    filter_backends = [filters.SearchFilter, DjangoFilterBackend, filters.OrderingFilter]
    
    search_fields = ['title', 'description', 'required_skills']
    
    filterset_fields = {
        'budget': ['gte', 'lte'],
        'deadline': ['gte', 'lte'],
    }
    
    ordering_fields = ['budget', 'created_at', 'deadline']