from rest_framework import serializers
from .models import PayoutRequest

class BuyTokenSerializer(serializers.Serializer):
    token_amount = serializers.IntegerField(min_value=1, required=True)

class CreatePaymentIntentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1.00, required=True)
    description = serializers.CharField(max_length=255, required=False, default="Balansni to'ldirish")

class ContractActionSerializer(serializers.Serializer):
    contract_id = serializers.UUIDField(help_text="Qaysi shartnoma uchun?")


class CreatePayoutRequestSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=1.00)
    method = serializers.ChoiceField(choices=PayoutRequest.METHOD_CHOICES)
    details = serializers.JSONField()


class PayoutRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayoutRequest
        fields = ['id', 'amount', 'method', 'details', 'status', 'rejection_reason', 'created_at']
