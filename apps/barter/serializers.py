from rest_framework import serializers
from .models import BarterSession, MentorshipRequest

class BarterSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = BarterSession
        fields = '__all__'
        read_only_fields = ['student', 'status', 'token_cost', 'created_at']

class MentorshipRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = MentorshipRequest
        fields = '__all__'
        read_only_fields = ['student', 'status', 'chat_room', 'created_at']