from django.db import transaction, models
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import BarterSession, MentorshipRequest
from .serializers import BarterSessionSerializer, MentorshipRequestSerializer, MatchmakingSerializer
from .matchmaking import AIMatchmakingService
from .services import BarterSessionService
from rest_framework.exceptions import ValidationError
from django.utils import timezone
from apps.chat.models import ChatRoom


@extend_schema_view(
    list=extend_schema(tags=['3. BARTER: Darslar (Sessions)']),
    create=extend_schema(tags=['3. BARTER: Darslar (Sessions)']),
)
class BarterSessionViewSet(viewsets.ModelViewSet):
    serializer_class = BarterSessionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return BarterSession.objects.filter(
            models.Q(student=self.request.user) | models.Q(mentor=self.request.user)
        )

    def perform_create(self, serializer):
        user = self.request.user
        
        # Kunlik 2 soat (120 daqiqa) limit tekshiruvi
        today = timezone.now().date()
        total_minutes = BarterSession.objects.filter(
            models.Q(student=user) | models.Q(mentor=user),
            scheduled_time__date=today
        ).exclude(status__in=['CANCELLED', 'REJECTED']).aggregate(
            total=models.Sum('duration_minutes')
        )['total'] or 0
        
        # Agar scheduled_time bugun bo'lsa tekshiramiz
        scheduled_time = serializer.validated_data.get('scheduled_time')
        duration = serializer.validated_data.get('duration_minutes', 60)
        
        if scheduled_time and scheduled_time.date() == today:
            if total_minutes + duration > 120:
                raise ValidationError("Bugungi 2 soatlik (120 daqiqa) limitingiz tugadi.")
                
        serializer.save(student=user)

    @extend_schema(summary="Darsni boshlash")
    @action(detail=True, methods=['post'])
    def start_session(self, request, pk=None):
        session = self.get_object()
        
        # Kunlik limit tekshiruvi (start qilish paytida ham, ob-havo o'zgargan bo'lsa)
        today = timezone.now().date()
        total_minutes = BarterSession.objects.filter(
            models.Q(student=request.user) | models.Q(mentor=request.user),
            scheduled_time__date=today
        ).exclude(id=session.id).exclude(status__in=['CANCELLED', 'REJECTED']).aggregate(
            total=models.Sum('duration_minutes')
        )['total'] or 0
        
        if total_minutes >= 120:
            return Response({"error": "Bugungi 2 soatlik limitingiz tugadi. Darsni boshlay olmaysiz."}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            session = BarterSessionService.start_session(session, request.user)
            return Response({"message": "Dars boshlandi!", "status": session.status})
        except ValidationError as e:
            return Response({"error": str(e.detail[0] if hasattr(e, 'detail') else e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(summary="Darsni yakunlash va Tokenlarni o'tkazish")
    @action(detail=True, methods=['post'])
    def complete_session(self, request, pk=None):
        session = self.get_object()
        try:
            session = BarterSessionService.complete_session(session, request.user)
            return Response({
                "message": "Dars muvaffaqiyatli yakunlandi. Tokenlar o'tkazildi.",
                "duration_minutes": session.duration_minutes,
                "earned_tokens": session.earned_tokens,
                "status": session.status
            })
        except ValidationError as e:
            return Response({"error": str(e.detail[0] if hasattr(e, 'detail') else e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        summary="🔥 AI Sherik topish (Matchmaking)",
        description="Bilgan va o'rganmoqchi bo'lgan ko'nikmalarni kiriting, AI sizga mos sheriklar topib beradi.",
        request=MatchmakingSerializer,
        tags=['3. BARTER: AI Matchmaking'],
    )
    @action(detail=False, methods=['post'], url_path='matchmaking')
    def matchmaking(self, request):
        serializer = MatchmakingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        matches = AIMatchmakingService.find_matches(
            user=request.user,
            skills_i_have=serializer.validated_data['skills_i_have'],
            skills_i_want=serializer.validated_data['skills_i_want'],
        )

        return Response({
            "count": len(matches),
            "matches": matches,
        })


@extend_schema_view(
    list=extend_schema(tags=['3. BARTER: Mentorlik (Mentorship)']),
    create=extend_schema(tags=['3. BARTER: Mentorlik (Mentorship)']),
)
class MentorshipRequestViewSet(viewsets.ModelViewSet):
    """
    Uzoq muddatli mentorlik kelishuvi.
    """
    serializer_class = MentorshipRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return MentorshipRequest.objects.filter(
            models.Q(student=self.request.user) | models.Q(mentor=self.request.user)
        )

    @transaction.atomic
    def perform_create(self, serializer):
        # 1. Taklif yaratamiz
        mentorship = serializer.save(student=self.request.user, status='NEGOTIATING')

        # 2. Avtomatik Chat xonasini ochamiz
        chat_room = ChatRoom.objects.create(name=f"Mentorlik: {mentorship.student.first_name} & {mentorship.mentor.first_name}")
        chat_room.participants.add(mentorship.student, mentorship.mentor)

        # 3. Bog'laymiz
        mentorship.chat_room = chat_room
        mentorship.save()

    @extend_schema(summary="Vaqtni kelishish (Negotiate)")
    @action(detail=True, methods=['post'])
    def negotiate(self, request, pk=None):
        mentorship = self.get_object()
        new_schedule = request.data.get('schedule')  # ["Mon 10:00"]

        if not new_schedule:
            return Response({"error": "Yangi vaqtni kiriting."}, status=400)

        mentorship.proposed_schedule = new_schedule
        mentorship.save()

        return Response({"message": "Yangi vaqt taklif qilindi. Chatda gaplashing."})

    @extend_schema(summary="Taklifni qabul qilish")
    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        mentorship = self.get_object()

        if request.user != mentorship.mentor:
            return Response({"error": "Faqat mentor qabul qila oladi."}, status=403)

        mentorship.status = 'ACCEPTED'
        mentorship.save()

        return Response({"message": "Mentorlik boshlandi! Tokenlar band qilindi."})