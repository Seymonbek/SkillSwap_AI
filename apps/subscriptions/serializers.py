from rest_framework import serializers
from .models import SubscriptionPlan, UserSubscription


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = ['name', 'slug', 'price', 'duration', 'features', 'description']


class UserSubscriptionSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source='plan.name', read_only=True)

    class Meta:
        model = UserSubscription
        fields = ['plan_name', 'start_date', 'end_date', 'is_active', 'is_valid']


class BuySubscriptionSerializer(serializers.Serializer):
    plan_slug = serializers.SlugField(required=True)