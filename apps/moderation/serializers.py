from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from apps.dispute.models import Dispute, DisputeEvidence
from apps.users.models import KYC, User
from apps.freelance.models import Contract

class AdminDisputeEvidenceSerializer(serializers.ModelSerializer):
    uploader_email = serializers.CharField(source='uploader.email', read_only=True)
    
    class Meta:
        model = DisputeEvidence
        fields = ['id', 'uploader_email', 'file', 'description', 'created_at']

class AdminDisputeSerializer(serializers.ModelSerializer):
    initiator_email = serializers.CharField(source='initiator.email', read_only=True)
    contract_title = serializers.CharField(source='contract.job.title', read_only=True)
    contract_amount = serializers.DecimalField(source='contract.total_amount', max_digits=12, decimal_places=2, read_only=True)
    evidences = AdminDisputeEvidenceSerializer(many=True, read_only=True)
    
    # Hal qilish uchun kerakli maydonlar (faqat yozish uchun)
    resolution_type = serializers.ChoiceField(choices=Dispute.RESOLUTION_CHOICES, write_only=True, required=False)
    refund_amount = serializers.DecimalField(max_digits=12, decimal_places=2, write_only=True, required=False)
    release_amount = serializers.DecimalField(max_digits=12, decimal_places=2, write_only=True, required=False)
    admin_comment = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Dispute
        fields = [
            'id', 'status', 'initiator_email', 'contract_title', 'contract_amount', 
            'reason', 'evidences', 'created_at', 
            'resolution', 'resolved_at', 'admin_comment',
            'resolution_type', 'refund_amount', 'release_amount'
        ]
        read_only_fields = ['status', 'resolution', 'resolved_at']


class AdminDisputeResolveSerializer(serializers.Serializer):
    resolution_type = serializers.ChoiceField(choices=Dispute.RESOLUTION_CHOICES, required=True)
    refund_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    release_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    admin_comment = serializers.CharField(required=False, allow_blank=True)

class AdminKYCSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source='user.email', read_only=True)
    
    # Tasdiqlash yoki rad etish uchun
    action = serializers.ChoiceField(choices=['APPROVE', 'REJECT'], write_only=True)
    rejection_reason = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = KYC
        fields = [
            'id', 'user_email', 'document_photo', 'selfie_photo', 
            'status', 'rejection_reason', 'created_at', 'action'
        ]
        read_only_fields = ['document_photo', 'selfie_photo', 'status', 'created_at']


class AdminKYCReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['APPROVE', 'REJECT'], write_only=True)
    rejection_reason = serializers.CharField(write_only=True, required=False, allow_blank=True)

class AdminUserSerializer(serializers.ModelSerializer):
    kyc_status = serializers.CharField(source='kyc_data.status', read_only=True, default='NOT_SUBMITTED')
    wallet_balance = serializers.DecimalField(source='wallet.usd_balance', max_digits=12, decimal_places=2, read_only=True)
    is_banned = serializers.SerializerMethodField()

    @extend_schema_field(serializers.BooleanField)
    def get_is_banned(self, obj):
        return not obj.is_active

    class Meta:
        model = User
        fields = [
            'id', 'email', 'first_name', 'last_name', 
            'is_banned', 'date_joined', 'last_login',
            'kyc_status', 'wallet_balance'
        ]


# ===== ANALYTICS SERIALIZERS (Swagger uchun) =====

class AnalyticsRevenueSerializer(serializers.Serializer):
    """Kunlik tushum hisoboti uchun javob formati."""
    date = serializers.DateField()
    escrow_release = serializers.DecimalField(max_digits=14, decimal_places=2)
    token_purchase = serializers.DecimalField(max_digits=14, decimal_places=2)
    subscription = serializers.DecimalField(max_digits=14, decimal_places=2)
    total = serializers.DecimalField(max_digits=14, decimal_places=2)


class AnalyticsTokenSerializer(serializers.Serializer):
    """Token aylanmasi statistikasi uchun javob formati."""
    total_tokens_in_circulation = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_tokens_burned = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_tokens_purchased = serializers.DecimalField(max_digits=14, decimal_places=2)


class AnalyticsPlatformStatsSerializer(serializers.Serializer):
    """Platforma statistikasi uchun javob formati."""
    total_users = serializers.IntegerField()
    active_users_30d = serializers.IntegerField()
    total_contracts = serializers.IntegerField()
    completed_contracts = serializers.IntegerField()
    active_disputes = serializers.IntegerField()
    total_barter_sessions = serializers.IntegerField()
