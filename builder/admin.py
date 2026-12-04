from django.contrib import admin
from .models import BuilderProfile, DailyProgressReport, NoticeResponse


@admin.register(BuilderProfile)
class BuilderProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'contractor', 'designation', 'phone', 'badge_number', 'created_at')
    list_filter = ('contractor',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'contractor__name', 'badge_number')


@admin.register(DailyProgressReport)
class DailyProgressReportAdmin(admin.ModelAdmin):
    list_display = (
        'report_date',
        'project',
        'contractor',
        'milestone_stage',
        'total_manpower',
        'progress_increment_pct',
        'verification_status',
        'created_at'
    )
    list_filter = ('verification_status', 'contractor', 'project__area_zone', 'report_date')
    search_fields = ('project__project_code', 'project__title', 'contractor__name', 'work_summary')
    date_hierarchy = 'report_date'


@admin.register(NoticeResponse)
class NoticeResponseAdmin(admin.ModelAdmin):
    list_display = ('notice', 'contractor', 'submitted_by', 'submitted_at')
    list_filter = ('contractor', 'submitted_at')
    search_fields = ('notice__notice_number', 'contractor__name', 'formal_explanation')
