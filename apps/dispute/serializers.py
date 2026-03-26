from rest_framework import serializers

class CreateDisputeSerializer(serializers.Serializer):
    contract_id = serializers.UUIDField(required=False)
    session_id = serializers.UUIDField(required=False)
    reason = serializers.CharField(min_length=20, help_text="Nega nizo ochyapsiz?")

    def validate(self, attrs):
        contract_id = attrs.get('contract_id')
        session_id = attrs.get('session_id')

        if not contract_id and not session_id:
            raise serializers.ValidationError("Nizo uchun contract_id yoki session_id yuborilishi shart.")
        if contract_id and session_id:
            raise serializers.ValidationError("Nizo faqat bitta obyektga bog'lanishi kerak: contract yoki session.")

        return attrs

class ResolveDisputeSerializer(serializers.Serializer):
    dispute_id = serializers.UUIDField()
    resolution = serializers.ChoiceField(choices=[
        ('REFUND_CLIENT', 'Mijozga qaytarish'),
        ('RELEASE_FREELANCER', 'Frilanserga berish'),
        ('SPLIT', 'Bo\'lish'),
    ])
    # Agar SPLIT bo'lsa, summalar kerak
    refund_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    release_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
