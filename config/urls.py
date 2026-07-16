"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
"""
from django.contrib import admin
from django.urls import include, path
from django.conf.urls.static import static
from django.conf import settings

urlpatterns = [
    path('', include('pages.urls')),
    path('admin/', admin.site.urls),
    path('assistant/', include('assistant.urls')),
    path('accounts/', include('accounts.urls')),
    path('dashboard/', include("dashboard.urls")),
    path('wallet/', include("wallet.urls")),
    path("profile/", include("profiles.urls")),
    path("api/", include("api.urls")),
]

urlpatterns += static(
    settings.MEDIA_URL,
    document_root=settings.MEDIA_ROOT
)

handler404 = "pages.views.custom_404"