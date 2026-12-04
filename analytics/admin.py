from django.contrib import admin
from .models import SimulationScenario, FundTrancheRelease


@admin.register(SimulationScenario)
class SimulationScenarioAdmin(admin.ModelAdmin):
    list_display = (
        'project',
        'scenario_name',
        'weather_days',
        'land_months',
        'material_inflation_pct',
        'shift_multiplier',
        'simulated_delay_days',
        'revised_budget_cr',
        'created_at',
    )
    list_filter = ('shift_multiplier', 'created_at')
    search_fields = ('scenario_name', 'project__title', 'project__project_code')


@admin.register(FundTrancheRelease)
class FundTrancheReleaseAdmin(admin.ModelAdmin):
    list_display = (
        'project',
        'tranche_number',
        'amount_cr',
        'required_physical_pct',
        'is_released',
        'release_status',
        'released_on',
    )
    list_filter = ('release_status', 'is_released', 'tranche_number')
    search_fields = ('project__title', 'project__project_code')
