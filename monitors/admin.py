from django.contrib import admin

from monitors.models import AlertChannel, Incident, Monitor, Ping


@admin.register(Monitor)
class MonitorAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "status", "schedule_seconds", "grace_seconds", "last_ping_at")
    list_filter = ("status",)
    search_fields = ("name", "slug")


@admin.register(Ping)
class PingAdmin(admin.ModelAdmin):
    list_display = ("monitor", "kind", "duration_ms", "remote_addr", "created_at")
    list_filter = ("kind",)


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("monitor", "started_at", "resolved_at", "reason")


@admin.register(AlertChannel)
class AlertChannelAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "endpoint_or_chat_id", "is_active")
    list_filter = ("kind", "is_active")
