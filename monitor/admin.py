from django.contrib import admin
from .models import AreaProject, MilestoneStage, SubTask, InspectionLog, PlannedAudit


class SubTaskInline(admin.TabularInline):
    model = SubTask
    extra = 1


class MilestoneStageInline(admin.TabularInline):
    model = MilestoneStage
    extra = 0
    fields = ('stage_order', 'title', 'progress_pct', 'is_blocked', 'blocker_reason')


class InspectionLogInline(admin.TabularInline):
    model = InspectionLog
    extra = 0
    fields = ('inspection_date', 'inspector_name', 'physical_pct_recorded', 'site_condition_tag')


class PlannedAuditInline(admin.TabularInline):
    model = PlannedAudit
    extra = 0
    fields = ('notice_code', 'audit_type', 'scheduled_date', 'lead_auditor', 'status')


@admin.register(AreaProject)
class AreaProjectAdmin(admin.ModelAdmin):
    list_display = (
        'project_code',
        'title',
        'public_slug',
        'area_zone',
        'sector',
        'contractor',
        'status',
        'physical_progress_pct',
        'financial_progress_display',
        'fund_mismatch_display',
        'delay_days',
        'target_deadline',
    )
    list_filter = ('status', 'area_zone', 'sector', 'contractor')
    search_fields = ('title', 'project_code', 'public_slug', 'chief_engineer', 'location_landmark')
    prepopulated_fields = {'public_slug': ('project_code', 'title')}
    date_hierarchy = 'start_date'
    inlines = [MilestoneStageInline, InspectionLogInline, PlannedAuditInline]

    @admin.display(description="Financial Progress")
    def financial_progress_display(self, obj):
        return f"{obj.financial_progress_pct}%"

    @admin.display(description="Fund Mismatch (>=20%)", boolean=True)
    def fund_mismatch_display(self, obj):
        return obj.has_fund_mismatch


@admin.register(PlannedAudit)
class PlannedAuditAdmin(admin.ModelAdmin):
    list_display = (
        'notice_code',
        'project',
        'audit_type',
        'scheduled_date',
        'scheduled_time',
        'lead_auditor',
        'status',
        'dispatched_at',
    )
    list_filter = ('status', 'audit_type', 'scheduled_date')
    search_fields = ('notice_code', 'project__title', 'project__project_code', 'lead_auditor')


@admin.register(MilestoneStage)
class MilestoneStageAdmin(admin.ModelAdmin):
    list_display = (
        'project',
        'stage_order',
        'title',
        'progress_pct',
        'is_blocked',
    )
    list_filter = ('is_blocked', 'stage_order', 'project__area_zone', 'project__sector')
    search_fields = ('title', 'project__title', 'project__project_code')
    inlines = [SubTaskInline]


@admin.register(SubTask)
class SubTaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'milestone', 'estimated_days', 'is_completed')
    list_filter = ('is_completed',)
    search_fields = ('title', 'milestone__title', 'milestone__project__title')


@admin.register(InspectionLog)
class InspectionLogAdmin(admin.ModelAdmin):
    list_display = (
        'project',
        'inspector_name',
        'inspection_date',
        'physical_pct_recorded',
        'site_condition_tag',
    )
    list_filter = ('site_condition_tag', 'inspection_date')
    search_fields = ('inspector_name', 'project__title', 'project__project_code', 'site_condition_tag')
