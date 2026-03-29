from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from .models import Job, Proposal, Contract, Milestone, WorkSubmission
from apps.users.models import User
from apps.users.serializers import UserSerializer
from drf_spectacular.utils import extend_schema_field


class JobParticipantSerializer(serializers.ModelSerializer):
    """Jobs modulida nested user ko'rinishi uchun ixcham serializer."""

    avatar_url = serializers.SerializerMethodField()
    is_verified = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'email', 'first_name', 'last_name',
            'avatar', 'avatar_url', 'location',
            'freelance_rating', 'is_verified',
        )

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_avatar_url(self, obj):
        if obj.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.avatar.url)
        return None

    @extend_schema_field(serializers.BooleanField())
    def get_is_verified(self, obj):
        return bool(getattr(obj, 'is_kyc_verified', False))

# Ish elonlari
class JobSerializer(serializers.ModelSerializer):
    # Mijoz haqida qisqacha malumot
    client_detail = JobParticipantSerializer(source='client', read_only=True)
    owner = JobParticipantSerializer(source='client', read_only=True)
    skills_required = serializers.SerializerMethodField()
    budget_min = serializers.SerializerMethodField()
    budget_max = serializers.SerializerMethodField()
    proposals_count = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            'id', 'client', 'client_detail', 'owner', 'title', 'description',
            'required_skills', 'skills_required', 'suggested_milestones', 'budget',
            'budget_min', 'budget_max', 'deadline', 'status', 'is_premium',
            'proposals_count', 'created_at'
        ]
        read_only_fields = ['client', 'status', 'created_at']

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_skills_required(self, obj):
        return obj.required_skills or []

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True))
    def get_budget_min(self, obj):
        return obj.budget

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True))
    def get_budget_max(self, obj):
        return obj.budget

    @extend_schema_field(serializers.IntegerField())
    def get_proposals_count(self, obj):
        annotated_value = getattr(obj, 'proposals_count', None)
        if annotated_value is not None:
            return annotated_value
        return obj.proposals.count()

# Takliflar
class ProposalSerializer(serializers.ModelSerializer):
    freelancer_detail = JobParticipantSerializer(source='freelancer', read_only=True)

    class Meta:
        model = Proposal
        fields = ['id', 'job', 'freelancer', 'freelancer_detail', 'cover_letter', 'proposed_price', 'status', 'created_at']
        read_only_fields = ['freelancer', 'status', 'created_at']

    def validate(self, data):
        """Validatsiya"""
        request = self.context.get('request')
        job = data.get('job')

        # O'z ishiga o'zi taklif yubora olmaydi
        if  job.client == request.user:
            raise ValidationError("Siz o'z loyihangizga taklig yubora olmaysiz!")

        if job.status != 'OPEN':
            raise ValidationError("Faqat ochiq ishlar uchun taklif yuborish mumkin.")

        # Bitta ishga faqat bir marta taklif yuborish mumkin
        if Proposal.objects.filter(job=job, freelancer=request.user).exists():
            raise ValidationError("Siz bu loyihaga allaqachon taklif yuborgansiz.")

        return data

# BOSQICHLAR (Milestones)
class MilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = ['id', 'contract', 'title', 'amount', 'status', 'due_date', 'created_at']
        read_only_fields = ['contract', 'status', 'created_at']

# Shartnomalar
class ContractSerializer(serializers.ModelSerializer):
    client_detail = UserSerializer(source='client' ,read_only=True)
    freelancer_detail = UserSerializer(source='freelancer' ,read_only=True)
    # Shartnoma ichida uning bosqichlarini ham ko'ramiz
    milestones = MilestoneSerializer(many=True, read_only=True)

    class Meta:
        model = Contract
        fields = ['id', 'job', 'client', 'client_detail', 'freelancer', 'freelancer_detail', 'total_amount', 'status', 'milestones', 'created_at']

class AIJobPromptSerializer(serializers.Serializer):
    prompt = serializers.CharField(
        required=True,
        min_length=10,
        help_text="Mijozning g'oyasi (Masalan: 'Menga Telegram bot kerak')"
    )


class ScopeRequestSerializer(serializers.Serializer):
    prompt = serializers.CharField(
        required=False,
        min_length=10,
        help_text="Scope yaratish uchun erkin matn."
    )
    job_id = serializers.UUIDField(
        required=False,
        help_text="Mavjud ish ID si. Berilsa, prompt job ma'lumotidan yig'iladi."
    )

    def validate(self, data):
        if not data.get('prompt') and not data.get('job_id'):
            raise ValidationError("`prompt` yoki `job_id` yuborish shart.")
        return data


class ResumeAnalyzerSerializer(serializers.Serializer):
    """CV tahlil qilish uchun input"""
    resume_text = serializers.CharField(
        required=True,
        min_length=50,
        help_text="CV matni (Kamida 50 belgi)"
    )


# 📦 ISHNI TOPSHIRISH (Work Submission)
class WorkSubmissionSerializer(serializers.ModelSerializer):
    freelancer_detail = UserSerializer(source='freelancer', read_only=True)

    class Meta:
        model = WorkSubmission
        fields = [
            'id', 'contract', 'freelancer', 'freelancer_detail',
            'file', 'link', 'comment', 'status',
            'revision_number', 'client_feedback', 'created_at'
        ]
        read_only_fields = ['freelancer', 'status', 'revision_number', 'client_feedback', 'created_at']

    def validate_file(self, value):
        """Fayl hajmini PlatformSettings dan tekshirish."""
        if value:
            from apps.common.models import PlatformSettings
            settings_obj = PlatformSettings.load()
            max_bytes = settings_obj.max_submission_file_mb * 1024 * 1024
            if value.size > max_bytes:
                raise ValidationError(
                    f"Fayl hajmi {settings_obj.max_submission_file_mb} MB dan oshmasligi kerak. "
                    f"Sizning faylingiz: {round(value.size / 1024 / 1024, 1)} MB"
                )
        return value

    def validate(self, data):
        """Kamida bitta fayl yoki link bo'lishi shart."""
        file = data.get('file')
        link = data.get('link', '')
        if not file and not link:
            raise ValidationError("Kamida bitta fayl yoki havola yuborish shart.")
        return data


class RevisionRequestSerializer(serializers.Serializer):
    """Mijoz qayta ishlash so'raganda feedback beradi."""
    feedback = serializers.CharField(
        required=True,
        min_length=5,
        help_text="Nima uchun qayta ishlash kerak? (Masalan: 'Rangni o'zgartiring')"
    )
