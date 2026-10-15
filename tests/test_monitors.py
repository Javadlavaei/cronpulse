import os
from datetime import timedelta

import django
import httpx
import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from monitors.models import AlertChannel, AlertKind, Incident, Monitor, MonitorStatus, PingKind  # noqa: E402
from monitors.services import dispatch_alert, evaluate_deadlines, record_ping  # noqa: E402


@pytest.fixture(autouse=True)
def _setup_db():
    call_command("migrate", "--run-syncdb", verbosity=0)
    Incident.objects.all().delete()
    AlertChannel.objects.all().delete()
    Monitor.objects.all().delete()
    yield


def test_start_and_ok_ping_measure_duration():
    monitor = Monitor.objects.create(name="nightly-backup", schedule_seconds=3600, grace_seconds=300)
    t0 = timezone.now()
    record_ping(monitor, kind=PingKind.START, now=t0)
    ping = record_ping(monitor, kind=PingKind.OK, now=t0 + timedelta(seconds=12))
    monitor.refresh_from_db()
    assert monitor.status == MonitorStatus.UP
    assert ping.duration_ms == 12000
    assert monitor.last_duration_ms == 12000


def test_deadline_evaluation_opens_and_ok_ping_resolves_incident():
    monitor = Monitor.objects.create(name="etl-sync", schedule_seconds=60, grace_seconds=30)
    t0 = timezone.now()
    record_ping(monitor, kind=PingKind.OK, now=t0)

    tripped = evaluate_deadlines(now=t0 + timedelta(seconds=120))
    assert [m.id for m in tripped] == [monitor.id]
    monitor.refresh_from_db()
    assert monitor.status == MonitorStatus.DOWN
    assert Incident.objects.filter(monitor=monitor, resolved_at__isnull=True).count() == 1

    record_ping(monitor, kind=PingKind.OK, now=t0 + timedelta(seconds=150))
    monitor.refresh_from_db()
    assert monitor.status == MonitorStatus.UP
    assert Incident.objects.filter(monitor=monitor, resolved_at__isnull=True).count() == 0


def test_alert_dispatch_sends_webhook_and_telegram():
    AlertChannel.objects.create(
        name="ops-webhook",
        kind=AlertKind.WEBHOOK,
        endpoint_or_chat_id="https://hooks.example.com/alert",
        secret_or_token="tok",
    )
    AlertChannel.objects.create(
        name="ops-tg",
        kind=AlertKind.TELEGRAM,
        endpoint_or_chat_id="12345",
        secret_or_token="bot-token",
    )
    monitor = Monitor.objects.create(name="billing", status=MonitorStatus.DOWN)
    hits = []

    def handler(request: httpx.Request) -> httpx.Response:
        hits.append(str(request.url))
        return httpx.Response(200, json={"ok": True})

    sent = dispatch_alert(
        monitor,
        "down",
        "Missed deadline",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert sent == 2
    assert any("hooks.example.com" in u for u in hits)
    assert any("api.telegram.org" in u for u in hits)


def test_api_ping_and_dashboard_views():
    client = Client()
    created = client.post(
        "/api/monitors/",
        data='{"name": "cache-warmer", "schedule_seconds": 300}',
        content_type="application/json",
    )
    assert created.status_code == 201
    slug = created.json()["slug"]

    ping_ok = client.get(f"/ping/{slug}/")
    assert ping_ok.status_code == 200
    assert ping_ok.json()["status"] == "up"

    ping_fail = client.post(f"/ping/{slug}/fail", data="exit 1", content_type="text/plain")
    assert ping_fail.status_code == 200
    assert ping_fail.json()["status"] == "down"

    pings = client.get(f"/api/monitors/{slug}/pings/").json()
    assert len(pings) == 2

    page = client.get("/")
    assert page.status_code == 200
    assert "cache-warmer" in page.content.decode("utf-8")

    assert client.delete(f"/api/monitors/{slug}/").status_code == 204
