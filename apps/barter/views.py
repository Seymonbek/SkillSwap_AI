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
from apps.notifications.services import NotificationService

def _normalize_schedule_input(raw_schedule):
    if raw_schedule is None:
        return []
    if isinstance(raw_schedule, str):
        raw_schedule = [raw_schedule]
    if not isinstance(raw_schedule, list):
        return []

    normalized = []
    for item in raw_schedule:
        if isinstance(item, dict):
            value = item.get('start') or item.get('time') or item.get('value')
        else:
            value = item
        if value:
            normalized.append(str(value).strip())
    return [item for item in normalized if item]


def _build_session_chat_room_name(session):
    student_name = session.student.get_full_name() or session.student.email
    mentor_name = session.mentor.get_full_name() or session.mentor.email
    return f"Barter darsi: {session.topic} ({student_name} / {mentor_name})"


@extend_schema_view(
    list=extend_schema(tags=['3. BARTER: Darslar (Sessions)']),
    create=extend_schema(tags=['3. BARTER: Darslar (Sessions)']),
)
class BarterSessionViewSet(viewsets.ModelViewSet):
    serializer_class = BarterSessionSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return BarterSession.objects.none()
        return BarterSession.objects.select_related('mentor', 'student', 'chat_room').filter(
            models.Q(student=self.request.user) | models.Q(mentor=self.request.user)
        ).order_by('-scheduled_time')

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        
        # Kunlik 2 soat (120 daqiqa) limit tekshiruvi
        today = timezone.now().date()
        total_minutes = BarterSession.objects.filter(
            models.Q(student=user) | models.Q(mentor=user),
            scheduled_time__date=today
        ).exclude(status='CANCELLED').aggregate(
            total=models.Sum('duration_minutes')
        )['total'] or 0
        
        # Agar scheduled_time bugun bo'lsa tekshiramiz
        scheduled_time = serializer.validated_data.get('scheduled_time')
        duration = serializer.validated_data.get('duration_minutes', 60)
        
        if scheduled_time and scheduled_time.date() == today:
            if total_minutes + duration > 120:
                raise ValidationError("Bugungi 2 soatlik (120 daqiqa) limitingiz tugadi.")
                
        session = serializer.save(student=user)
        chat_room = ChatRoom.objects.create(
            name=_build_session_chat_room_name(session),
            is_group=False,
            can_add_participants=False,
        )
        chat_room.participants.add(session.student, session.mentor)
        session.chat_room = chat_room
        session.save(update_fields=['chat_room'])
        NotificationService.send_notification(
            user=session.mentor,
            title="Yangi barter so'rovi",
            message=f"{user.get_full_name() or user.email} sizga '{session.topic}' bo'yicha barter dars so'rovi yubordi.",
            notification_type='BARTER',
            action_url=f"/chat/{chat_room.id}?session={session.id}",
            entity_type='barter_session',
            entity_id=session.id,
        )

    @extend_schema(summary="Darsni boshlash")
    @action(detail=True, methods=['post'])
    def start_session(self, request, pk=None):
        session = self.get_object()
        
        # Kunlik limit tekshiruvi (start qilish paytida ham, ob-havo o'zgargan bo'lsa)
        today = timezone.now().date()
        total_minutes = BarterSession.objects.filter(
            models.Q(student=request.user) | models.Q(mentor=request.user),
            scheduled_time__date=today
        ).exclude(id=session.id).exclude(status='CANCELLED').aggregate(
            total=models.Sum('duration_minutes')
        )['total'] or 0
        
        if total_minutes >= 120:
            return Response({"error": "Bugungi 2 soatlik limitingiz tugadi. Darsni boshlay olmaysiz."}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            session = BarterSessionService.start_session(session, request.user)
            return Response({"message": "Dars boshlandi!", "status": session.status})
        except ValidationError as e:
            return Response({"error": str(e.detail[0] if hasattr(e, 'detail') else e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(summary="Sessiyani mentor tasdiqlashi")
    @action(detail=True, methods=['post'])
    def confirm_session(self, request, pk=None):
        session = self.get_object()
        try:
            session = BarterSessionService.confirm_session(session, request.user)
            NotificationService.send_notification(
                user=session.student,
                title="Barter darsi tasdiqlandi",
                message=f"'{session.topic}' darsi mentor tomonidan tasdiqlandi.",
                notification_type='BARTER',
                entity_type='barter_session',
                entity_id=session.id,
            )
            return Response({"message": "Sessiya tasdiqlandi.", "status": session.status})
        except ValidationError as e:
            return Response({"error": str(e.detail[0] if hasattr(e, 'detail') else e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(summary="Darsni yakunlash va Tokenlarni o'tkazish")
    @action(detail=True, methods=['post'])
    def complete_session(self, request, pk=None):
        session = self.get_object()
        try:
            session = BarterSessionService.complete_session(session, request.user)
            other_party = session.student if request.user == session.mentor else session.mentor
            NotificationService.send_notification(
                user=other_party,
                title="Barter darsi yakunlandi",
                message=f"'{session.topic}' darsi yakunlandi. O'tkazilgan token: {session.earned_tokens}.",
                notification_type='BARTER',
                entity_type='barter_session',
                entity_id=session.id,
            )
            return Response({
                "message": "Dars muvaffaqiyatli yakunlandi. Tokenlar o'tkazildi.",
                "duration_minutes": session.duration_minutes,
                "earned_tokens": session.earned_tokens,
                "status": session.status
            })
        except ValidationError as e:
            return Response({"error": str(e.detail[0] if hasattr(e, 'detail') else e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(summary="Sessiyani bekor qilish")
    @action(detail=True, methods=['post'])
    def cancel_session(self, request, pk=None):
        session = self.get_object()
        try:
            session = BarterSessionService.cancel_session(session, request.user)
            other_party = session.student if request.user == session.mentor else session.mentor
            NotificationService.send_notification(
                user=other_party,
                title="Barter darsi bekor qilindi",
                message=f"'{session.topic}' darsi bekor qilindi.",
                notification_type='BARTER',
                entity_type='barter_session',
                entity_id=session.id,
            )
            return Response({"message": "Sessiya bekor qilindi.", "status": session.status})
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
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return MentorshipRequest.objects.none()
        return MentorshipRequest.objects.select_related('mentor', 'student', 'chat_room').filter(
            models.Q(student=self.request.user) | models.Q(mentor=self.request.user)
        ).order_by('-created_at')

    @transaction.atomic
    def perform_create(self, serializer):
        mentor = serializer.validated_data['mentor']
        existing_request = MentorshipRequest.objects.filter(
            mentor=mentor,
            student=self.request.user,
            status__in=['PENDING', 'NEGOTIATING', 'ACCEPTED']
        ).exists()
        if existing_request:
            raise ValidationError("Bu mentor bilan allaqachon faol mentorlik so'rovingiz mavjud.")

        # 1. Taklif yaratamiz
        mentorship = serializer.save(student=self.request.user, status='NEGOTIATING')

        # 2. Avtomatik Chat xonasini ochamiz
        chat_room = ChatRoom.objects.create(
            name=f"Mentorlik: {mentorship.student.first_name} & {mentorship.mentor.first_name}",
            is_group=False,
            can_add_participants=False,
        )
        chat_room.participants.add(mentorship.student, mentorship.mentor)

        # 3. Bog'laymiz
        mentorship.chat_room = chat_room
        mentorship.save()
        NotificationService.send_notification(
            user=mentor,
            title="Yangi mentorlik so'rovi",
            message=f"{self.request.user.get_full_name() or self.request.user.email} sizga mentorlik so'rovi yubordi.",
            notification_type='BARTER',
            entity_type='mentorship_request',
            entity_id=mentorship.id,
        )

    @extend_schema(summary="Vaqtni kelishish (Negotiate)")
    @action(detail=True, methods=['post'])
    def negotiate(self, request, pk=None):
        mentorship = self.get_object()
        if mentorship.status not in ['NEGOTIATING', 'PENDING']:
            return Response({"error": "Bu mentorlik so'rovida vaqtni endi kelishib bo'lmaydi."}, status=400)
        if request.user not in [mentorship.student, mentorship.mentor]:
            return Response({"error": "Ruxsat yo'q."}, status=403)
        new_schedule = _normalize_schedule_input(
            request.data.get('schedule', request.data.get('proposed_schedule'))
        )

        if not new_schedule:
            return Response({"error": "Yangi vaqtni kiriting."}, status=400)

        mentorship.proposed_schedule = new_schedule
        mentorship.status = 'NEGOTIATING'
        mentorship.save(update_fields=['proposed_schedule', 'status'])

        return Response({"message": "Yangi vaqt taklif qilindi. Chatda gaplashing."})

    @extend_schema(summary="Taklifni qabul qilish")
    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        mentorship = self.get_object()

        if request.user != mentorship.mentor:
            return Response({"error": "Faqat mentor qabul qila oladi."}, status=403)
        if mentorship.status not in ['NEGOTIATING', 'PENDING']:
            return Response({"error": "Bu mentorlik so'rovi allaqachon yakunlangan."}, status=400)
        proposed_schedule = mentorship.proposed_schedule or _normalize_schedule_input(
            request.data.get('schedule', request.data.get('proposed_schedule'))
        )
        if not proposed_schedule:
            return Response({"error": "Qabul qilishdan oldin kamida bitta vaqt kelishilgan bo'lishi kerak."}, status=400)

        if mentorship.proposed_schedule != proposed_schedule:
            mentorship.proposed_schedule = proposed_schedule
        mentorship.status = 'ACCEPTED'
        mentorship.save(update_fields=['status', 'proposed_schedule'])
        NotificationService.send_notification(
            user=mentorship.student,
            title="Mentorlik qabul qilindi",
            message="Mentor sizning mentorlik so'rovingizni qabul qildi.",
            notification_type='BARTER',
            entity_type='mentorship_request',
            entity_id=mentorship.id,
        )

        return Response({
            "message": "Mentorlik qabul qilindi.",
            "status": mentorship.status,
            "chat_room_id": mentorship.chat_room_id,
            "schedule": mentorship.proposed_schedule,
        })

    @extend_schema(summary="Mentorlik so'rovini rad etish")
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        mentorship = self.get_object()

        if request.user != mentorship.mentor:
            return Response({"error": "Faqat mentor rad eta oladi."}, status=403)
        if mentorship.status not in ['PENDING', 'NEGOTIATING']:
            return Response({"error": "Bu mentorlik so'rovi endi rad etilmaydi."}, status=400)

        mentorship.status = 'REJECTED'
        mentorship.save(update_fields=['status'])
        NotificationService.send_notification(
            user=mentorship.student,
            title="Mentorlik rad etildi",
            message="Mentor sizning mentorlik so'rovingizni rad etdi.",
            notification_type='BARTER',
            entity_type='mentorship_request',
            entity_id=mentorship.id,
        )
        return Response({"message": "Mentorlik so'rovi rad etildi.", "status": mentorship.status})

    @extend_schema(summary="Mentorlikni yakunlash")
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        mentorship = self.get_object()

        if request.user not in [mentorship.student, mentorship.mentor]:
            return Response({"error": "Ruxsat yo'q."}, status=403)
        if mentorship.status != 'ACCEPTED':
            return Response({"error": "Faqat qabul qilingan mentorlikni yakunlash mumkin."}, status=400)

        mentorship.status = 'COMPLETED'
        mentorship.save(update_fields=['status'])
        other_party = mentorship.student if request.user == mentorship.mentor else mentorship.mentor
        NotificationService.send_notification(
            user=other_party,
            title="Mentorlik yakunlandi",
            message="Mentorlik kelishuvi yakunlandi.",
            notification_type='BARTER',
            entity_type='mentorship_request',
            entity_id=mentorship.id,
        )
        return Response({"message": "Mentorlik yakunlandi.", "status": mentorship.status})

    @extend_schema(summary="Mentorlikni bekor qilish")
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        mentorship = self.get_object()

        if request.user not in [mentorship.student, mentorship.mentor]:
            return Response({"error": "Ruxsat yo'q."}, status=403)
        if mentorship.status in ['COMPLETED', 'REJECTED', 'CANCELLED']:
            return Response({"error": "Bu mentorlik so'rovini endi bekor qilib bo'lmaydi."}, status=400)
        if mentorship.status == 'ACCEPTED':
            return Response({"error": "Faol mentorlikni bekor qilish o'rniga uni yakunlang."}, status=400)

        mentorship.status = 'CANCELLED'
        mentorship.save(update_fields=['status'])
        other_party = mentorship.student if request.user == mentorship.mentor else mentorship.mentor
        NotificationService.send_notification(
            user=other_party,
            title="Mentorlik bekor qilindi",
            message="Mentorlik so'rovi bekor qilindi.",
            notification_type='BARTER',
            entity_type='mentorship_request',
            entity_id=mentorship.id,
        )
        return Response({"message": "Mentorlik so'rovi bekor qilindi.", "status": mentorship.status})
