from rest_framework import serializers
from django.utils import timezone
from apps.users.serializers import UserLiteSerializer
from .models import BarterSession, MentorshipRequest

class BarterSessionSerializer(serializers.ModelSerializer):
    mentor_detail = UserLiteSerializer(source='mentor', read_only=True)
    student_detail = UserLiteSerializer(source='student', read_only=True)

    class Meta:
        model = BarterSession
        fields = '__all__'
        read_only_fields = ['student', 'status', 'token_cost', 'started_at', 'ended_at', 'earned_tokens', 'chat_room', 'created_at']

    def validate(self, attrs):
        request = self.context.get('request')
        mentor = attrs.get('mentor') or getattr(self.instance, 'mentor', None)
        scheduled_time = attrs.get('scheduled_time') or getattr(self.instance, 'scheduled_time', None)
        topic = attrs.get('topic') or getattr(self.instance, 'topic', None)

        if request and mentor and request.user == mentor:
            raise serializers.ValidationError("O'zingizga o'zingiz barter dars yarata olmaysiz.")

        if scheduled_time and scheduled_time <= timezone.now():
            raise serializers.ValidationError("Dars vaqtini kelajakdan tanlang.")

        if request and mentor and scheduled_time and topic and self.instance is None:
            duplicate_exists = BarterSession.objects.filter(
                mentor=mentor,
                student=request.user,
                scheduled_time=scheduled_time,
                topic=topic,
                status__in=['PENDING', 'SCHEDULED', 'CONFIRMED', 'IN_PROGRESS'],
            ).exists()
            if duplicate_exists:
                raise serializers.ValidationError("Xuddi shu barter sessiyasi allaqachon mavjud.")

        return attrs

    def validate_duration_minutes(self, value):
        if value < 15:
            raise serializers.ValidationError("Dars davomiyligi kamida 15 daqiqa bo'lishi kerak.")
        if value > 180:
            raise serializers.ValidationError("Bitta dars 180 daqiqadan oshmasligi kerak.")
        return value

class MentorshipRequestSerializer(serializers.ModelSerializer):
    mentor_detail = UserLiteSerializer(source='mentor', read_only=True)
    student_detail = UserLiteSerializer(source='student', read_only=True)

    class Meta:
        model = MentorshipRequest
        fields = '__all__'
        read_only_fields = ['student', 'status', 'chat_room', 'created_at']

    def validate(self, attrs):
        request = self.context.get('request')
        mentor = attrs.get('mentor') or getattr(self.instance, 'mentor', None)

        if request and mentor and request.user == mentor:
            raise serializers.ValidationError("O'zingizga mentorlik so'rovi yubora olmaysiz.")

        return attrs

    def validate_duration_months(self, value):
        if value < 1:
            raise serializers.ValidationError("Mentorlik davomiyligi kamida 1 oy bo'lishi kerak.")
        if value > 12:
            raise serializers.ValidationError("Mentorlik davomiyligi 12 oydan oshmasligi kerak.")
        return value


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
