import django.db.models.deletion
from django.db import migrations, models

import monitors.models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="AlertChannel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100)),
                ("kind", models.CharField(choices=[("webhook", "Webhook"), ("telegram", "Telegram")], max_length=16)),
                ("endpoint_or_chat_id", models.CharField(max_length=255)),
                ("secret_or_token", models.CharField(blank=True, default="", max_length=255)),
                ("is_active", models.BooleanField(default=True)),
            ],
        ),
        migrations.CreateModel(
            name="Monitor",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slug", models.CharField(default=monitors.models.generate_slug, max_length=64, unique=True)),
                ("name", models.CharField(max_length=120)),
                ("schedule_seconds", models.PositiveIntegerField(default=3600)),
                ("grace_seconds", models.PositiveIntegerField(default=300)),
                ("status", models.CharField(choices=[("new", "New"), ("up", "Up"), ("down", "Down"), ("paused", "Paused")], default="new", max_length=12)),
                ("last_ping_at", models.DateTimeField(blank=True, null=True)),
                ("last_start_at", models.DateTimeField(blank=True, null=True)),
                ("last_duration_ms", models.PositiveIntegerField(blank=True, null=True)),
                ("next_deadline_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="Incident",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("started_at", models.DateTimeField()),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("reason", models.CharField(blank=True, default="", max_length=255)),
                ("monitor", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="incidents", to="monitors.monitor")),
            ],
            options={"ordering": ["-started_at", "-id"]},
        ),
        migrations.CreateModel(
            name="Ping",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("ok", "OK"), ("start", "Start"), ("fail", "Fail")], default="ok", max_length=10)),
                ("remote_addr", models.CharField(blank=True, default="", max_length=64)),
                ("duration_ms", models.PositiveIntegerField(blank=True, null=True)),
                ("body_preview", models.CharField(blank=True, default="", max_length=512)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("monitor", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="pings", to="monitors.monitor")),
            ],
            options={"ordering": ["-created_at", "-id"]},
        ),
    ]
