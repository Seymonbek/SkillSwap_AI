from django.contrib import admin
from .models import Category, Skill, UserSkill, BarterSession


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name']

@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'created_at']
    list_filter = ['category']
    search_fields = ['name']

@admin.register(UserSkill)
class UserSkillAdmin(admin.ModelAdmin):
    list_display = ['user', 'skill', 'skill_type', 'experience_level']
    list_filter = ['skill_type', 'experience_level']

@admin.register(BarterSession)
class BarterSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'mentor', 'student', 'skill', 'status', 'duration_minutes', 'earned_tokens', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('mentor__email', 'student__email', 'skill__name')
    readonly_fields = ('duration_minutes', 'earned_tokens', 'started_at', 'ended_at')