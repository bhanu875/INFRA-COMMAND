from django.urls import path
from . import views

app_name = 'monitor'

urlpatterns = [
    # Main Page Views
    path('', views.explorer_view, name='explorer'),
    path('project/<int:pk>/', views.dossier_view, name='dossier'),
    path('manage/', views.manage_entry_view, name='manage_entry'),

    # JSON API Endpoints for live UI interactivity
    path('api/subtask/<int:task_id>/toggle/', views.api_subtask_toggle, name='api_subtask_toggle'),
    path('api/milestone/<int:stage_id>/blocker/', views.api_milestone_blocker, name='api_milestone_blocker'),
    path('api/milestone/<int:stage_id>/resolve-blocker/', views.api_resolve_blocker, name='api_resolve_blocker'),
    path('api/audit/<int:audit_id>/dispatch/', views.api_dispatch_audit_notice, name='api_dispatch_audit_notice'),

    # Compatibility routes
    path('simulator/', views.simulator_view, name='simulator'),
    path('contractors/', views.contractors_view, name='contractors'),
    path('api/simulate/<int:project_id>/', views.api_simulate, name='api_simulate'),
]
