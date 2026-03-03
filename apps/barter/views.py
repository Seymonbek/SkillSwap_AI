from drf_spectacular.utils import extend_schema_view, extend_schema
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Category, Skill, UserSkill, BarterSession
from .serializers import CategorySerializer, SkillSerializer, UserSkillSerializer, BarterSessionSerializer
from apps.users.serializers import UserSerializer
from .services import BarterSessionService
import uuid


@extend_schema_view(
    list=extend_schema(summary="Barcha kategoriyalarni olish", tags=['1. BARTER: Kategoriyalar va Skillar']),
    retrieve=extend_schema(summary="Bitta kategoriyani ko'rish", tags=['1. BARTER: Kategoriyalar va Skillar']),
)

class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Hamma ko'rishi mumkin bo'lgan kategoriyalar ro'yxati"""
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]


@extend_schema_view(
    list=extend_schema(summary="Mening skillarimni ko'rish", tags=['2. BARTER: Mening Skillarim (Iqtisodiy Portret)']),
    create=extend_schema(summary="Yangi skill qo'shish (O'rgataman/O'rganaman)", tags=['2. BARTER: Mening Skillarim (Iqtisodiy Portret)']),
    retrieve=extend_schema(summary="Bitta skillni ko'rish", tags=['2. BARTER: Mening Skillarim (Iqtisodiy Portret)']),
    update=extend_schema(summary="Skillni to'liq yangilash", tags=['2. BARTER: Mening Skillarim (Iqtisodiy Portret)']),
    partial_update=extend_schema(summary="Skillni qisman yangilash", tags=['2. BARTER: Mening Skillarim (Iqtisodiy Portret)']),
    destroy=extend_schema(summary="Skillni o'chirib tashlash", tags=['2. BARTER: Mening Skillarim (Iqtisodiy Portret)']),
)

class UserSkillViewSet(viewsets.ModelViewSet):
    """Foydalanuvchi o'z bilimlarini boshqarishi (CRUD)"""
    queryset = UserSkill.objects.all()
    serializer_class = UserSkillSerializer

    def get_queryset(self):
        # Faqat o'zimga tegishli skillarni ko'raman
        return UserSkill.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Skill qo'shayotganda user ni avtomatik biriktiramiz
        serializer.save(user=self.request.user)


    # MATCHMAKING(Sherik topish)
    @extend_schema(summary="Menga mos sheriklarni topish (AI Match)", tags=['3. AI MATCHMAKING (Sherik topish)'])
    @action(detail=False, methods=['get'], url_path='find-matches')
    def find_matches(self, request):
        user = request.user

        # 1. Men o'rganmoqchi bo'lgan skillar
        my_learn_ids = UserSkill.objects.filter(user=user, skill_type='LEARN').values_list('skill_id', flat=True)

        # 2. Men o'rgata oladigan skillar
        my_teach_ids = UserSkill.objects.filter(user=user, skill_type='TEACH').values_list('skill_id', flat=True)

        # 3. ALGORITM: Shundayodamlarni topki:
        # Ular men o'rganmoqchi bo'lgan narsanio o'rgatsin va ular men biladigan narsani o'rganmoqchi bo'lsin
        potential_partners = UserSkill.objects.filter(skill_id__in=my_learn_ids, skill_type='TEACH').exclude(user=user).filter(
            user__user_skills__skill_id__in=my_teach_ids,
            user__user_skills__skill_type='LEARN'
        ).select_related('user').distinct()

        # Natijani chiqarish
        matched_user = [item.user for item in potential_partners]
        serializer = UserSkillSerializer(matched_user, many=True)
        return Response(serializer.data)


@extend_schema_view(
    list=extend_schema(tags=['1. BARTER: Darslar va Vaqt (Sessions)']),
    create=extend_schema(tags=['1. BARTER: Darslar va Vaqt (Sessions)']),
    retrieve=extend_schema(tags=['1. BARTER: Darslar va Vaqt (Sessions)']),
)
class BarterSessionViewSet(viewsets.ModelViewSet):
    queryset = BarterSession.objects.all().order_by('-created_at')
    serializer_class = BarterSessionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Faqat o'zim ishtirok etgan darslar
        user = self.request.user
        return BarterSession.objects.filter(mentor=user) | BarterSession.objects.filter(student=user)

    @extend_schema(summary="Darsni boshlash (Taymerni yoqish)", tags=['1. BARTER: Darslar va Vaqt (Sessions)'])
    @action(detail=True, methods=['post'], url_path='start')
    def start(self, request, pk=None):
        session = self.get_object()
        try:
            BarterSessionService.start_session(session, request.user)
            return Response({"message": "Dars boshlandi! Vaqt ketyabdi... ⏱"})
        except Exception as e:
            return Response({"error": str(e)}, status=400)

    @extend_schema(summary="Darsni tugatish (Vaqtni Tokenga aylantirish)",tags=['1. BARTER: Darslar va Vaqt (Sessions)'])
    @action(detail=True, methods=['post'], url_path='complete')
    def complete(self, request, pk=None):
        session = self.get_object()
        try:
            session = BarterSessionService.complete_session(session, request.user)
            return Response({
                "message": "Dars muvaffaqiyatli yakunlandi!",
                "duration_minutes": session.duration_minutes,
                "earned_tokens": session.earned_tokens
            })
        except Exception as e:
            return Response({"error": str(e)}, status=400)

    def perform_create(self, serializer):
        session = serializer.save()
        room_name = f"SkillSwap_Session_{session.id.hex}"
        jitsi_link = f"https://meet.jit.si/{room_name}"

        session.video_room_url = jitsi_link
        session.save()