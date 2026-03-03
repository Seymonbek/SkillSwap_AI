from rest_framework import serializers

class CreateDisputeSerializer(serializers.Serializer):
    contract_id = serializers.IntegerField()
    reason = serializers.CharField(min_length=20, help_text="Nega nizo ochyapsiz?")

class ResolveDisputeSerializer(serializers.Serializer):
    dispute_id = serializers.IntegerField()
    resolution = serializers.ChoiceField(choices=[
        ('REFUND_CLIENT', 'Mijozga qaytarish'),
        ('RELEASE_FREELANCER', 'Frilanserga berish'),
        ('SPLIT', 'Bo\'lish'),
    ])
    # Agar SPLIT bo'lsa, summalar kerak
    refund_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    release_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)