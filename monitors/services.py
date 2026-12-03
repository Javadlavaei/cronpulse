from __future__ import annotations

import logging
from datetime import timedelta

import httpx
from django.db import transaction
from django.utils import timezone

from monitors.models import (
    AlertChannel,
    AlertKind,
    Incident,
    Monitor,
    MonitorStatus,
    Ping,
    PingKind,
)

logger = logging.getLogger("cronpulse")


def dispatch_alert(
    monitor: Monitor,
    event: str,
    reason: str,
    *,
    client: httpx.Client | None = None,
) -> int:
    channels = list(AlertChannel.objects.filter(is_active=True))
    if not channels:
        return 0

    sent = 0
    owns_client = client is None
    http = client or httpx.Client(timeout=8.0)
    try:
        for ch in channels:
            try:
                if ch.kind == AlertKind.WEBHOOK:
                    headers = {"Content-Type": "application/json"}
                    if ch.secret_or_token:
                        headers["Authorization"] = f"Bearer {ch.secret_or_token}"
                    resp = http.post(
                        ch.endpoint_or_chat_id,
                        json={
                            "event": event,
                            "monitor": monitor.name,
                            "slug": monitor.slug,
                            "status": monitor.status,
                            "reason": reason,
                        },
                        headers=headers,
                    )
                    resp.raise_for_status()
                elif ch.kind == AlertKind.TELEGRAM:
                    url = f"https://api.telegram.org/bot{ch.secret_or_token}/sendMessage"
                    text = f"[cronpulse] {event.upper()}: {monitor.name}\n{reason}"
                    resp = http.post(
                        url,
                        json={"chat_id": ch.endpoint_or_chat_id, "text": text},
                    )
                    resp.raise_for_status()
                sent += 1
            except Exception as exc:
                logger.warning("alert delivery failed for %s: %s", ch.name, exc)
    finally:
        if owns_client:
            http.close()
    return sent


def record_ping(
    monitor: Monitor,
    *,
    kind: str = PingKind.OK,
    remote_addr: str = "",
    body: str = "",
    now=None,
    client: httpx.Client | None = None,
) -> Ping:
    moment = now or timezone.now()
    duration_ms = None
    alert_event = None
    alert_reason = ""

    with transaction.atomic():
        prev_status = monitor.status
        if kind == PingKind.START:
            monitor.last_start_at = moment
            monitor.save(update_fields=["last_start_at"])
        elif kind == PingKind.OK:
            if monitor.last_start_at is not None:
                delta = (moment - monitor.last_start_at).total_seconds()
                if delta >= 0:
                    duration_ms = int(delta * 1000)
                monitor.last_start_at = None
            monitor.status = MonitorStatus.UP
            monitor.last_ping_at = moment
            monitor.last_duration_ms = duration_ms
            monitor.next_deadline_at = moment + timedelta(
                seconds=monitor.schedule_seconds + monitor.grace_seconds
            )
            monitor.save(
                update_fields=[
                    "status",
                    "last_ping_at",
                    "last_start_at",
                    "last_duration_ms",
                    "next_deadline_at",
                ]
            )
            open_incidents = monitor.incidents.filter(resolved_at__isnull=True)
            if open_incidents.exists():
                open_incidents.update(resolved_at=moment)
            if prev_status == MonitorStatus.DOWN:
                alert_event = "recovered"
                alert_reason = "Received healthy heartbeat ping."
        elif kind == PingKind.FAIL:
            monitor.status = MonitorStatus.DOWN
            monitor.last_ping_at = moment
            monitor.last_start_at = None
            monitor.save(update_fields=["status", "last_ping_at", "last_start_at"])
            if not monitor.incidents.filter(resolved_at__isnull=True).exists():
                Incident.objects.create(
                    monitor=monitor,
                    started_at=moment,
                    reason=(body.strip()[:200] or "Explicit failure signal received."),
                )
            if prev_status != MonitorStatus.DOWN:
                alert_event = "down"
                alert_reason = body.strip()[:200] or "Explicit failure signal received."

        ping = Ping.objects.create(
            monitor=monitor,
            kind=kind,
            remote_addr=remote_addr[:64],
            duration_ms=duration_ms,
            body_preview=body[:512],
        )

    if alert_event:
        dispatch_alert(monitor, alert_event, alert_reason, client=client)
    return ping


def evaluate_deadlines(*, now=None, client: httpx.Client | None = None) -> list[Monitor]:
    moment = now or timezone.now()
    overdue = list(
        Monitor.objects.filter(
            status=MonitorStatus.UP,
            next_deadline_at__lt=moment,
        )
    )
    tripped: list[Monitor] = []
    for monitor in overdue:
        with transaction.atomic():
            monitor.status = MonitorStatus.DOWN
            monitor.save(update_fields=["status"])
            if not monitor.incidents.filter(resolved_at__isnull=True).exists():
                Incident.objects.create(
                    monitor=monitor,
                    started_at=moment,
                    reason="Missed scheduled heartbeat deadline.",
                )
        dispatch_alert(monitor, "down", "Missed scheduled heartbeat deadline.", client=client)
        tripped.append(monitor)
    return tripped
