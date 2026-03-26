from rest_framework import serializers
from .models import PlatformSettings


class PlatformSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSettings
        fields = '__all__'


class LivenessResponseSerializer(serializers.Serializer):
    status = serializers.CharField()


class ReadinessChecksSerializer(serializers.Serializer):
    database = serializers.BooleanField()
    cache = serializers.BooleanField()
    channel_layer = serializers.BooleanField()


class ReadinessResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    checks = ReadinessChecksSerializer()


class MetricsPayloadSerializer(serializers.Serializer):
    users_total = serializers.IntegerField()
    jobs_open = serializers.IntegerField()
    contracts_active = serializers.IntegerField()
    payouts_pending = serializers.IntegerField()
    transactions_pending = serializers.IntegerField()


class MetricsResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    metrics = MetricsPayloadSerializer()
