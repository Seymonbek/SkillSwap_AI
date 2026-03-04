from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.views import APIView
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page

from .models import Job, Proposal, Contract, Milestone
from .serializers import JobSerializer, ProposalSerializer, ContractSerializer, MilestoneSerializer, \
    AIJobPromptSerializer
    
# TO'G'RILANDI: EscrowService endi payments app ichida
from apps.payments.services import EscrowService
from .services import AIScopeGeneratorService, JobCreationService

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
    queryset = Job.objects.select_related('client').all().order_by('-created_at')
    serializer_class = JobSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def perform_create(self, serializer):
        # Ish yaratganda avtomatik Mijoz qilib belgilaymiz
        serializer.save(client=self.request.user)

    # 🔥 KESHLASH (5 daqiqa)
    # Ishlar ro'yxati tez o'zgarishi mumkin, shuning uchun 5 daqiqa yetarli.
    @method_decorator(cache_page(60 * 5))
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


# Takliflar
@extend_schema_view(
    list=extend_schema(tags=['4. FREELANCE: Takliflar (Proposals)']),
    create=extend_schema(tags=['4. FREELANCE: Takliflar (Proposals)']),
    retrieve=extend_schema(tags=['4. FREELANCE: Takliflar (Proposals)']),
)

class ProposalViewSet(viewsets.ModelViewSet):
    serializer_class = ProposalSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Swagger (drf-spectacular) skaner qilayotganda xato bermasligi uchun
        if getattr(self, "swagger_fake_view", False):
            return Proposal.objects.none()

        # 🔥 OPTIMIZATSIYA: select_related
        return Proposal.objects.select_related('freelancer', 'job').filter(freelancer=self.request.user)

    def perform_create(self, serializer):
        serializer.save(freelancer=self.request.user)

    @extend_schema(summary="Taklifni qabul qilish (Shartnoma tuzish)", tags=['4. FREELANCE: Takliflar (Proposals)'])
    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        proposal = self.get_object()

        # Faqat ish egasi qabul qila oladi
        if proposal.job.client != request.user:
            return Response({"error": "Siz bu taklifni qabul qila olmaysiz!"}, status=403)

        proposal.status = "ACCEPTED"
        proposal.save()

        return Response({"message": "Taklif qabul qilindi. Shartnoma tuzildi!"})


# Shartnomalar
@extend_schema_view(
    list=extend_schema(tags=['4. FREELANCE: Shartnomalar (Contracts)']),
    retrieve=extend_schema(tags=['4. FREELANCE: Shartnomalar (Contracts)']),
)

class ContractViewSet(viewsets.ReadOnlyModelViewSet):
    # 🔥 OPTIMIZATSIYA
    queryset = Contract.objects.select_related('client', 'freelancer', 'job').all()
    serializer_class = ContractSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Faqat o'zim ishtirok etgan shartnomalar
        return self.queryset.filter(client=self.request.user) | self.queryset.filter(freelancer=self.request.user)


# Bosqichlar va escrow
@extend_schema_view(
    list=extend_schema(tags=['4. FREELANCE: Moliya va Escrow']),
    create=extend_schema(tags=['4. FREELANCE: Moliya va Escrow']),
    retrieve=extend_schema(tags=['4. FREELANCE: Moliya va Escrow']),
)
class MilestoneViewSet(viewsets.ModelViewSet):
    # 🔥 OPTIMIZATSIYA
    queryset = Milestone.objects.select_related('contract').all()
    serializer_class = MilestoneSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Milestone.objects.filter(contract__client=self.request.user) | Milestone.objects.filter(contract__freelancer=self.request.user)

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
    serializer_class = AIJobPromptSerializer  # 🔥 Swagger endi shuni ko'rib tinchlanadi!

    def post(self, request, *args, **kwargs):
        # 1. Kelayotgan ma'lumotni tekshiramiz (Validatsiya)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # Agar xato bo'lsa, avtomat 400 qaytaradi

        user_prompt = serializer.validated_data['prompt']

        try:
            # 2. Service ni ishga tushiramiz (AI + DB)
            # Eslatma: Bu yerda Gemini API Key kerak bo'ladi (lekin xatolik shu yerga kelganda chiqadi)
            draft_job = JobCreationService.create_draft_job_from_ai(request.user, user_prompt)

            # 3. Natija qaytaramiz
            return Response({
                "success": True,
                "message": "Loyiha muvaffaqiyatli tahlil qilindi.",
                "data": {
                    "job_id": draft_job.id,
                    "title": draft_job.title,
                    "description": draft_job.description,
                    "required_skills": draft_job.required_skills,
                    "suggested_milestones": draft_job.suggested_milestones,
                    "status": draft_job.status
                }
            }, status=status.HTTP_201_CREATED)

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
            return Response({
                "success": True,
                "message": "AI loyihani muvaffaqiyatli tahlil qildi va qoralama yaratdi.",
                "data": {
                    "job_id": draft_job.id,
                    "title": draft_job.title,
                    "description": draft_job.description,
                    "required_skills": draft_job.required_skills,
                    "suggested_milestones": draft_job.suggested_milestones,
                    "status": draft_job.status
                }
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            # Xatolikni terminalga ham chiqaramiz
            print(f"Xatolik yuz berdi: {str(e)}")
            return Response(
                {"success": False, "error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )