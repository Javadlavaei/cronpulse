from django.urls import path

from monitors import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("health/", views.health, name="health"),
    path("ping/<slug:slug>/", views.ping_monitor, {"kind": "ok"}, name="ping-ok"),
    path("ping/<slug:slug>/<str:kind>", views.ping_monitor, name="ping-kind"),
    path("api/monitors/", views.api_monitors, name="api-monitors"),
    path("api/monitors/<slug:slug>/", views.api_monitor_detail, name="api-monitor-detail"),
    path("api/monitors/<slug:slug>/pings/", views.api_monitor_pings, name="api-monitor-pings"),
]
