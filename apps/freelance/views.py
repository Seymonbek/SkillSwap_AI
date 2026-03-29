import json

from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view
from django.db import models as db_models
from django.shortcuts import get_object_or_404

from .models import Job, Proposal, Contract, Milestone, WorkSubmission
from .serializers import (
    JobSerializer, ProposalSerializer, ContractSerializer, MilestoneSerializer,
    AIJobPromptSerializer, ResumeAnalyzerSerializer, ScopeRequestSerializer,
    WorkSubmissionSerializer, RevisionRequestSerializer,
)
from apps.common.pagination import StandardResultsSetPagination
from apps.payments.services import EscrowService
from .services import JobCreationService, AIResumeService, AIScopeGeneratorService
from .delivery import DeliveryService

# ISH E'LONLARI (JOBS)
@extend_schema_view(
    list=extend_schema(tags=['4. FREELANCE: Ishlar va Loyihalar']),
    create=extend_schema(tags=['4. FREELANCE: Ishlar va Loyihalar']),
    retrieve=extend_schema(tags=['4. FREELANCE: Ishlar va Loyihalar']),
    update=extend_schema(tags=['4. FREELANCE: Ishlar va Loyihalar']),
    destroy=extend_schema(tags=['4. FREELANCE: Ishlar va Loyihalar']),
)

class JobViewSet(viewsets.ModelViewSet):
    # 🔥 OPTIMIZATSIYA: select_related('client')
    # Har bir ish uchun alohida client so'rovi ketmasligi uchun
    # queryset = Job.objects.select_related('client').all().order_by('-created_at') # Moved to get_queryset
    serializer_class = JobSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    pagination_class = StandardResultsSetPagination
    search_fields = ['title', 'description', 'required_skills']
    filterset_fields = {
        'status': ['exact'],
        'budget': ['gte', 'lte'],
        'deadline': ['gte', 'lte'],
        'is_premium': ['exact'],
    }
    ordering_fields = ['budget', 'created_at', 'deadline']

    def perform_create(self, serializer):
        # Qo'lda yaratilgan joblar default OPEN bo'lsin, AI draft esa service orqali alohida yaratiladi.
        requested_status = str(self.request.data.get('status') or '').upper()
        status_value = requested_status if requested_status in {'OPEN', 'DRAFT'} else 'OPEN'
        serializer.save(client=self.request.user, status=status_value)

    # 🔥 KESHLASH (5 daqiqa)
    # Ishlar ro'yxati tez o'zgarishi mumkin, shuning uchun 5 daqiqa yetarli.
    @extend_schema(summary="Cached list of jobs")
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        queryset = (
            Job.objects.select_related('client')
            .annotate(proposals_count=db_models.Count('proposals'))
            .order_by('-created_at')
        )

        if not self.request.user.is_authenticated:
            return queryset.filter(status='OPEN')

        return queryset

    def get_object(self):
        obj = super().get_object()
        if self.request.method not in permissions.SAFE_METHODS and obj.client != self.request.user:
            self.permission_denied(self.request, message="Faqat ish egasi e'lonni o'zgartira oladi.")
        return obj


# Takliflar
@extend_schema_view(
    list=extend_schema(tags=['4. FREELANCE: Takliflar (Proposals)']),
    create=extend_schema(tags=['4. FREELANCE: Takliflar (Proposals)']),
    retrieve=extend_schema(tags=['4. FREELANCE: Takliflar (Proposals)']),
)

class ProposalViewSet(viewsets.ModelViewSet):
    serializer_class = ProposalSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    search_fields = ['cover_letter', 'job__title', 'job__description']
    filterset_fields = {
        'job': ['exact'],
        'status': ['exact'],
    }
    ordering_fields = ['created_at', 'proposed_price']

    def get_queryset(self):
        # Swagger (drf-spectacular) skaner qilayotganda xato bermasligi uchun
        if getattr(self, "swagger_fake_view", False):
            return Proposal.objects.none()

        # 🔥 OPTIMIZATSIYA: select_related
        return Proposal.objects.select_related('freelancer', 'job', 'job__client').filter(
            db_models.Q(freelancer=self.request.user) | db_models.Q(job__client=self.request.user)
        ).order_by('-created_at')

    def perform_create(self, serializer):
        serializer.save(freelancer=self.request.user)

    def get_object(self):
        obj = super().get_object()
        if self.action in {'update', 'partial_update', 'destroy'} and obj.freelancer != self.request.user:
            self.permission_denied(self.request, message="Faqat taklif egasi uni o'zgartira oladi.")
        return obj

    @extend_schema(
        summary="Taklifni qabul qilish (Shartnoma tuzish)",
        tags=['4. FREELANCE: Takliflar (Proposals)'],
        request=None,
    )
    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        proposal = self.get_object()

        # Faqat ish egasi qabul qila oladi
        if proposal.job.client != request.user:
            return Response({"error": "Siz bu taklifni qabul qila olmaysiz!"}, status=403)

        if proposal.status != "PENDING":
            return Response({"error": "Faqat kutilayotgan taklifni qabul qilish mumkin."}, status=400)

        proposal.status = "ACCEPTED"
        proposal.save()

        contract, created = Contract.objects.get_or_create(
            job=proposal.job,
            defaults={
                "client": proposal.job.client,
                "freelancer": proposal.freelancer,
                "total_amount": proposal.proposed_price,
                "status": "ACTIVE",
            },
        )

        if not created:
            contract.client = proposal.job.client
            contract.freelancer = proposal.freelancer
            contract.total_amount = proposal.proposed_price
            contract.status = "ACTIVE"
            contract.save(update_fields=["client", "freelancer", "total_amount", "status"])

        proposal.job.status = "IN_PROGRESS"
        proposal.job.save(update_fields=["status"])
        Proposal.objects.filter(job=proposal.job).exclude(pk=proposal.pk).update(status="REJECTED")

        return Response({
            "message": "Taklif qabul qilindi. Shartnoma tuzildi!",
            "contract_id": contract.id,
            "job_id": proposal.job.id,
            "job_status": proposal.job.status,
        })


# Shartnomalar
@extend_schema_view(
    list=extend_schema(tags=['4. FREELANCE: Shartnomalar (Contracts)']),
    retrieve=extend_schema(tags=['4. FREELANCE: Shartnomalar (Contracts)']),
)

class ContractViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ContractSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Contract.objects.none()
        # 🔥 OPTIMIZATSIYA: select_related
        return Contract.objects.select_related('client', 'freelancer', 'job').filter(
            db_models.Q(client=self.request.user) | db_models.Q(freelancer=self.request.user)
        )


# Bosqichlar va escrow
@extend_schema_view(
    list=extend_schema(tags=['4. FREELANCE: Moliya va Escrow']),
    create=extend_schema(tags=['4. FREELANCE: Moliya va Escrow']),
    retrieve=extend_schema(tags=['4. FREELANCE: Moliya va Escrow']),
)
class MilestoneViewSet(viewsets.ModelViewSet):
    serializer_class = MilestoneSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Milestone.objects.none()
        return Milestone.objects.select_related('contract').filter(
            db_models.Q(contract__client=self.request.user) | db_models.Q(contract__freelancer=self.request.user)
        )

    # Pulni muzlatish
    @extend_schema(summary="Bosqichni moliyalashtirish (Pulni muzlatish)", tags=['4. FREELANCE: Moliya va Escrow'])
    @action(detail=True, methods=['post'])
    def fund(self, request, pk=None):
        milestone = self.get_object()
        try:
            # Biz yozgan xavfsiz Escrow xizmatini chaqiramiz
            EscrowService.fund_milestone(milestone, request.user)
            return Response({"message": "Pul muvaffaqiyatli muzlatildi!"})
        except Exception as e:
            return Response({"error": str(e)}, status=400)

    @extend_schema(summary="Ishni qabul qilish va Pulni to'lash", tags=['4. FREELANCE: Moliya va Escrow'])
    @action(detail=True, methods=['post'])
    def release(self, request, pk=None):
        milestone = self.get_object()
        try:
            EscrowService.release_milestone(milestone, request.user)
            return Response({"message": "Pul Frilanserga o'tkazib berildi. Ish yakunlandi!"})
        except Exception as e:
            return Response({"error": str(e)}, status=400)


class GenerateScopeAPIView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ScopeRequestSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        job_id = serializer.validated_data.get('job_id')
        user_prompt = serializer.validated_data.get('prompt')

        if job_id:
            job = get_object_or_404(Job.objects.select_related('client'), pk=job_id)
            if job.client != request.user and job.status != 'OPEN':
                return Response(
                    {"success": False, "error": "Bu ish uchun scope ko'rishga ruxsat yo'q."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            skills = ", ".join(job.required_skills or []) or "Ko'nikmalar ko'rsatilmagan"
            user_prompt = (
                f"Loyiha nomi: {job.title}\n"
                f"Tavsif: {job.description}\n"
                f"Ko'nikmalar: {skills}\n"
                f"Byudjet: {job.budget or 'Noma`lum'}\n"
                f"Muddat: {job.deadline or 'Noma`lum'}"
            )

        try:
            scope_data = AIScopeGeneratorService.generate_scope(user_prompt)
            scope_text = scope_data.get('description') or json.dumps(scope_data, ensure_ascii=False, indent=2)

            return Response({
                "success": True,
                "message": "Loyiha muvaffaqiyatli tahlil qilindi.",
                "scope": scope_text,
                "analysis": scope_data,
                "data": scope_data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {"success": False, "error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class GenerateAndSaveScopeAPIView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AIJobPromptSerializer  # 🔥 MANA SHU NARSANI SWAGGER QIDIRAYOTGAN EDI!

    def post(self, request, *args, **kwargs):
        # 1. Kelayotgan ma'lumotni (prompt) tekshiramiz
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # Agar 10 ta harfdan kam bo'lsa, avtomat 400 xato qaytadi

        prompt = serializer.validated_data['prompt']

        try:
            # 2. Service orqali AI ni chaqiramiz va Bazaga saqlaymiz
            draft_job = JobCreationService.create_draft_job_from_ai(request.user, prompt)

            # 3. Natijani qaytaramiz
            job_payload = {
                "job_id": draft_job.id,
                "title": draft_job.title,
                "description": draft_job.description,
                "required_skills": draft_job.required_skills,
                "suggested_milestones": draft_job.suggested_milestones,
                "budget": draft_job.budget,
                "deadline": draft_job.deadline,
                "status": draft_job.status,
            }
            return Response({
                "success": True,
                "message": "AI loyihani muvaffaqiyatli tahlil qildi va qoralama yaratdi.",
                **job_payload,
                "data": job_payload,
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            # Xatolikni terminalga ham chiqaramiz
            print(f"Xatolik yuz berdi: {str(e)}")
            return Response(
                {"success": False, "error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ResumeAnalyzerAPIView(GenericAPIView):
    """
    🔥 AI Resume Analyzer — CV ni tahlil qilish.
    Gemini orqali frilanserning CV sini professional tarzda baholaydi.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ResumeAnalyzerSerializer

    @extend_schema(
        summary="AI orqali CV tahlil qilish",
        description="CV matnini yuborasiz, AI sizga kuchli va kuchsiz tomonlarni aytadi.",
        tags=['4. FREELANCE: AI Xizmatlari'],
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            analysis = AIResumeService.analyze_resume(
                resume_text=serializer.validated_data['resume_text']
            )
            return Response({
                "success": True,
                "analysis": analysis,
            })
        except Exception as e:
            return Response(
                {"success": False, "error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# 📦 ISHNI TOPSHIRISH (Work Submission)
class WorkSubmissionViewSet(viewsets.ModelViewSet):
    """
    📦 Frilanser ishni topshiradi, Mijoz qabul/rad qiladi.
    
    - POST /submissions/ — Yangi ish topshirish
    - GET /submissions/ — Barcha topshiriqlar
    - POST /submissions/{id}/approve/ — Mijoz qabul qiladi
    - POST /submissions/{id}/request-revision/ — Mijoz qayta ishlashni so'raydi
    """
    serializer_class = WorkSubmissionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return WorkSubmission.objects.none()
        user = self.request.user
        return WorkSubmission.objects.filter(
            db_models.Q(freelancer=user) | db_models.Q(contract__client=user)
        ).select_related('contract', 'freelancer')

    def perform_create(self, serializer):
        """Frilanser ishni topshiradi."""
        contract = serializer.validated_data['contract']
        self.created_submission = DeliveryService.submit_work(
            contract=contract,
            freelancer=self.request.user,
            file=serializer.validated_data.get('file'),
            link=serializer.validated_data.get('link', ''),
            comment=serializer.validated_data.get('comment', ''),
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        output = WorkSubmissionSerializer(self.created_submission, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED, headers=headers)

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        """Mijoz ishni qabul qiladi → Pul Escrow dan frilanserga o'tadi."""
        submission = self.get_object()
        try:
            DeliveryService.approve_submission(submission, request.user)
            return Response(
                {"detail": "Ish muvaffaqiyatli qabul qilindi! Pul frilanserga o'tkazildi."},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=True, methods=['post'], url_path='request-revision',
            serializer_class=RevisionRequestSerializer)
    def request_revision(self, request, pk=None):
        """Mijoz qayta ishlashni so'raydi."""
        submission = self.get_object()
        serializer = RevisionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            DeliveryService.request_revision(
                submission=submission,
                client=request.user,
                feedback=serializer.validated_data['feedback']
            )
            return Response(
                {"detail": "Qayta ishlash so'rovi yuborildi. Frilanser xabardor qilindi."},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
