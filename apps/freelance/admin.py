from django.contrib import admin
from .models import Job, Proposal, Contract, Milestone

@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ('title', 'client', 'budget', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('title', 'client__email')

@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ('job', 'freelancer', 'proposed_price', 'status')
    list_filter = ('status',)

@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    list_display = ('job', 'client', 'freelancer', 'total_amount', 'status')

@admin.register(Milestone)
class MilestoneAdmin(admin.ModelAdmin):
    list_display = ('contract', 'title', 'amount', 'status')
    list_filter = ('status',)