from django.contrib import admin
from .models import Contractor, ShowCauseNotice, CitizenVerification


@admin.register(Contractor)
class ContractorAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'registration_id',
        'contact_person',
        'phone',
        'email',
        'reliability_score',
        'quality_rating',
        'is_blacklisted',
    )
    list_filter = ('is_blacklisted', 'reliability_score')
    search_fields = ('name', 'registration_id', 'contact_person', 'email')


@admin.register(ShowCauseNotice)
class ShowCauseNoticeAdmin(admin.ModelAdmin):
    list_display = (
        'notice_number',
        'project',
        'contractor',
        'violation_type',
        'delay_days_cited',
        'penalty_lakhs',
        'issued_date',
        'response_deadline',
    )
    list_filter = ('violation_type', 'issued_date')
    search_fields = ('notice_number', 'contractor__name', 'project__title', 'project__project_code')


@admin.register(CitizenVerification)
class CitizenVerificationAdmin(admin.ModelAdmin):
    list_display = (
        'citizen_name',
        'project',
        'locality',
        'observation_status',
        'created_at',
    )
    list_filter = ('observation_status', 'created_at')
    search_fields = ('citizen_name', 'locality', 'project__title', 'project__project_code')
