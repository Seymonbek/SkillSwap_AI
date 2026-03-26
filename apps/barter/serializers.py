from rest_framework import serializers
from apps.users.serializers import UserLiteSerializer
from .models import BarterSession, MentorshipRequest

class BarterSessionSerializer(serializers.ModelSerializer):
    mentor_detail = UserLiteSerializer(source='mentor', read_only=True)
    student_detail = UserLiteSerializer(source='student', read_only=True)

    class Meta:
        model = BarterSession
        fields = '__all__'
        read_only_fields = ['student', 'status', 'token_cost', 'started_at', 'ended_at', 'earned_tokens', 'created_at']

class MentorshipRequestSerializer(serializers.ModelSerializer):
    mentor_detail = UserLiteSerializer(source='mentor', read_only=True)
    student_detail = UserLiteSerializer(source='student', read_only=True)

    class Meta:
        model = MentorshipRequest
        fields = '__all__'
        read_only_fields = ['student', 'status', 'chat_room', 'created_at']


class MatchmakingSerializer(serializers.Serializer):
    """AI Matchmaking uchun input serializer"""
    skills_i_have = serializers.CharField(
        required=True,
        min_length=2,
        help_text="Men bilgan ko'nikmalar (masalan: 'Python, Django, REST API')"
    )
    skills_i_want = serializers.CharField(
        required=True,
        min_length=2,
        help_text="O'rganmoqchi bo'lgan ko'nikmalar (masalan: 'Dizayn, Figma, UI/UX')"
    )