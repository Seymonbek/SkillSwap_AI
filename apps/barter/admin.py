from django.contrib import admin
from .models import BarterSession, MentorshipRequest

@admin.register(BarterSession)
class BarterSessionAdmin(admin.ModelAdmin):
    list_display = ('mentor', 'student', 'topic', 'scheduled_time', 'status')
    list_filter = ('status', 'scheduled_time')
    search_fields = ('topic', 'mentor__email', 'student__email')

@admin.register(MentorshipRequest)
class MentorshipRequestAdmin(admin.ModelAdmin):
    list_display = ('mentor', 'student', 'status', 'duration_months', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('mentor__email', 'student__email', 'message')