from django.urls import path
from . import views

app_name = 'analytics'

urlpatterns = [
    # Main Page Views
    path('', views.analytics_dashboard_view, name='dashboard'),
    path('simulator/', views.simulator_view, name='simulator'),
    path('funds/', views.fund_auditor_view, name='fund_auditor'),
    path('logs/', views.logs_explorer_view, name='logs_explorer'),
    path('logs/export/csv/', views.export_logs_csv, name='export_logs_csv'),
    path('export/csv/', views.export_portfolio_csv, name='export_portfolio_csv'),

    # JSON API Endpoints
    path('api/charts/portfolio/', views.api_portfolio_charts, name='api_portfolio_charts'),
    path('api/simulate/<int:project_id>/', views.api_simulate, name='api_simulate'),
    path('api/simulate/<int:project_id>/save/', views.api_save_scenario, name='api_save_scenario'),
    path('api/tranche/<int:tranche_id>/release/', views.api_release_tranche, name='api_release_tranche'),
]
