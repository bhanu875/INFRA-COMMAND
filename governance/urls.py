from django.urls import path
from . import views

app_name = 'governance'

urlpatterns = [
    # Page 6: Contractor Scorecards & Legal Notices
    path('contractors/', views.contractors_view, name='contractors'),
    path('api/contractor/<int:contractor_id>/blacklist/', views.api_toggle_blacklist, name='api_toggle_blacklist'),
    path('api/notice/create/', views.api_create_notice, name='api_create_notice'),

    # Page 7: Public Citizen Transparency Beacon
    path('beacon/', views.public_beacon_view, name='public_beacon'),
    path('verify/<slug:public_slug>/', views.public_beacon_view, name='public_beacon_verify'),
]
