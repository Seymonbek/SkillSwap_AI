from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from .models import Job, Proposal, Contract, Milestone
from apps.users.serializers import UserSerializer

# Ish elonlari
class JobSerializer(serializers.ModelSerializer):
    # Mijoz haqida qisqacha malumot
    client_detail = UserSerializer(source='client' ,read_only=True)

    class Meta:
        model = Job
        fields = ['id', 'client', 'client_detail', 'title', 'description',
                  'budget', 'deadline', 'status', 'created_at']
        read_only_fields = ['client', 'status', 'created_at']

# Takliflar
class ProposalSerializer(serializers.ModelSerializer):
    freelancer_detail = UserSerializer(source='freelancer' ,read_only=True)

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