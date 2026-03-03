from rest_framework import serializers
from .models import Category, Skill, UserSkill, BarterSession

class SkillSerializer(serializers.ModelSerializer):
    category_name = serializers.ReadOnlyField(source='category.name')

    class Meta:
        model = Skill
        fields = ['id', 'name', 'category', 'category_name']

class CategorySerializer(serializers.ModelSerializer):
    # Kategoriya ichida unga tegishli hamma skillarni ham chiqarib beradi
    skills = SkillSerializer(many=True, read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'icon', 'skills']

class UserSkillSerializer(serializers.ModelSerializer):
    skill_name = serializers.ReadOnlyField(source='skill.name')

    class Meta:
        model = UserSkill
        fields = ['id', 'skill', 'skill_name', 'skill_type', 'experience_level']

class BarterSessionSerializer(serializers.ModelSerializer):
    mentor_email = serializers.ReadOnlyField(source='mentor.email')
    student_email = serializers.ReadOnlyField(source='student.email')
    skill_name = serializers.ReadOnlyField(source='skill.name')

    class Meta:
        model = BarterSession
        fields =['id', 'mentor', 'mentor_email', 'student', 'student_email', 'skill', 'skill_name', 'status', 'started_at', 'ended_at', 'duration_minutes', 'earned_tokens', 'created_at']
        read_only_fields =['status', 'started_at', 'ended_at', 'duration_minutes', 'earned_tokens', 'created_at']