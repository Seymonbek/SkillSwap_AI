from rest_framework import serializers

class BuyTokenSerializer(serializers.Serializer):
    token_amount = serializers.IntegerField(min_value=1, required=True)

class CreatePaymentIntentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1.00, required=True)
    description = serializers.CharField(max_length=255, required=False, default="Balansni to'ldirish")

class ContractActionSerializer(serializers.Serializer):
    contract_id = serializers.IntegerField(help_text="Qaysi shartnoma uchun?")