"""
URL configuration for infra_command project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('monitor.urls')),
    path('analytics/', include('analytics.urls')),
    path('governance/', include('governance.urls')),
    path('builder/', include('builder.urls')),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
