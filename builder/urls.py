from django.urls import path
from . import views

app_name = 'builder'

urlpatterns = [
    # Auth
    path('login/', views.builder_login_view, name='login'),
    path('logout/', views.builder_logout_view, name='logout'),

    # Builder Workspace
    path('', views.builder_dashboard_view, name='dashboard'),
    path('project/<int:pk>/', views.builder_project_detail_view, name='project_detail'),

    # Daily Progress Reports (EOD Logs)
    path('dpr/new/', views.builder_dpr_create_view, name='dpr_create'),
    path('dpr/', views.builder_dpr_list_view, name='dpr_list'),
    path('dpr/<int:pk>/', views.builder_dpr_detail_view, name='dpr_detail'),

    # Statutory Notices & Audits Inbox
    path('notices/', views.builder_notices_view, name='notices'),
    path('notices/<int:notice_id>/respond/', views.builder_respond_notice_view, name='respond_notice'),

    # Review Action from Head / Chief Engineer
    path('api/dpr/<int:pk>/verify/', views.api_verify_dpr, name='api_verify_dpr'),
]
