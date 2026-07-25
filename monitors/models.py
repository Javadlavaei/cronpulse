from __future__ import annotations

import secrets

from django.db import models


def generate_slug() -> str:
    return secrets.token_urlsafe(6).lower().replace("_", "-")


class MonitorStatus(models.TextChoices):
    NEW = "new", "New"
    UP = "up", "Up"
    DOWN = "down", "Down"
    PAUSED = "paused", "Paused"


class PingKind(models.TextChoices):
    OK = "ok", "OK"
    START = "start", "Start"
    FAIL = "fail", "Fail"


class AlertKind(models.TextChoices):
    WEBHOOK = "webhook", "Webhook"
    TELEGRAM = "telegram", "Telegram"


class Monitor(models.Model):
    slug = models.CharField(max_length=64, unique=True, default=generate_slug)
    name = models.CharField(max_length=120)
    schedule_seconds = models.PositiveIntegerField(default=3600)
    grace_seconds = models.PositiveIntegerField(default=300)
    status = models.CharField(
        max_length=12,
        choices=MonitorStatus.choices,
        default=MonitorStatus.NEW,
    )
    last_ping_at = models.DateTimeField(null=True, blank=True)
    last_start_at = models.DateTimeField(null=True, blank=True)
    last_duration_ms = models.PositiveIntegerField(null=True, blank=True)
    next_deadline_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.status})"


class Ping(models.Model):
    monitor = models.ForeignKey(Monitor, on_delete=models.CASCADE, related_name="pings")
    kind = models.CharField(max_length=10, choices=PingKind.choices, default=PingKind.OK)
    remote_addr = models.CharField(max_length=64, blank=True, default="")
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    body_preview = models.CharField(max_length=512, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class Incident(models.Model):
    monitor = models.ForeignKey(Monitor, on_delete=models.CASCADE, related_name="incidents")
    started_at = models.DateTimeField()
    resolved_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-started_at", "-id"]

    @property
    def is_open(self) -> bool:
        return self.resolved_at is None


class AlertChannel(models.Model):
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=16, choices=AlertKind.choices)
    endpoint_or_chat_id = models.CharField(max_length=255)
    secret_or_token = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return f"{self.name} ({self.kind})"
