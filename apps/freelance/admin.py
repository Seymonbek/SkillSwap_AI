from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Job, Proposal, Contract, Milestone, WorkSubmission

@admin.register(Job)
class JobAdmin(ModelAdmin):
    list_display = ('title', 'client', 'budget', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('title', 'client__email')

@admin.register(Proposal)
class ProposalAdmin(ModelAdmin):
    list_display = ('job', 'freelancer', 'proposed_price', 'status')
    list_filter = ('status',)

@admin.register(Contract)
class ContractAdmin(ModelAdmin):
    list_display = ('job', 'client', 'freelancer', 'total_amount', 'status', 'ai_disclaimer_client', 'ai_disclaimer_freelancer')
    list_filter = ('status', 'ai_disclaimer_client', 'ai_disclaimer_freelancer')

@admin.register(Milestone)
class MilestoneAdmin(ModelAdmin):
    list_display = ('contract', 'title', 'amount', 'status')
    list_filter = ('status',)

@admin.register(WorkSubmission)
class WorkSubmissionAdmin(ModelAdmin):
    list_display = ('contract', 'freelancer', 'status', 'revision_number', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('freelancer__email', 'comment')
    readonly_fields = ('contract', 'freelancer', 'file', 'link', 'comment', 'revision_number', 'created_at')