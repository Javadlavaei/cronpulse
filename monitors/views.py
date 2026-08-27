from __future__ import annotations

import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods

from monitors.models import Incident, Monitor, PingKind
from monitors.services import record_ping


def _serialize_monitor(m: Monitor) -> dict:
    return {
        "slug": m.slug,
        "name": m.name,
        "status": m.status,
        "schedule_seconds": m.schedule_seconds,
        "grace_seconds": m.grace_seconds,
        "last_ping_at": m.last_ping_at.isoformat() if m.last_ping_at else None,
        "last_duration_ms": m.last_duration_ms,
        "next_deadline_at": m.next_deadline_at.isoformat() if m.next_deadline_at else None,
    }


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@csrf_exempt
@require_http_methods(["GET", "POST"])
def ping_monitor(request, slug: str, kind: str = PingKind.OK):
    if kind not in (PingKind.OK, PingKind.START, PingKind.FAIL):
        return JsonResponse({"error": "invalid ping kind"}, status=400)
    monitor = get_object_or_404(Monitor, slug=slug)
    body = request.body.decode("utf-8", errors="replace") if request.body else ""
    ping = record_ping(
        monitor,
        kind=kind,
        remote_addr=request.META.get("REMOTE_ADDR", ""),
        body=body,
    )
    return JsonResponse(
        {
            "ok": True,
            "slug": monitor.slug,
            "status": monitor.status,
            "kind": ping.kind,
            "duration_ms": ping.duration_ms,
        }
    )


@csrf_exempt
@require_http_methods(["GET", "POST"])
def api_monitors(request):
    if request.method == "GET":
        return JsonResponse([_serialize_monitor(m) for m in Monitor.objects.all()], safe=False)

    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "invalid JSON"}, status=400)
    name = str(payload.get("name", "")).strip()
    if not name:
        return JsonResponse({"error": "name is required"}, status=400)
    monitor = Monitor.objects.create(
        name=name,
        schedule_seconds=max(10, int(payload.get("schedule_seconds", 3600))),
        grace_seconds=max(0, int(payload.get("grace_seconds", 300))),
    )
    return JsonResponse(_serialize_monitor(monitor), status=201)


@csrf_exempt
@require_http_methods(["GET", "DELETE"])
def api_monitor_detail(request, slug: str):
    monitor = get_object_or_404(Monitor, slug=slug)
    if request.method == "DELETE":
        monitor.delete()
        return JsonResponse({}, status=204)
    return JsonResponse(_serialize_monitor(monitor))


@require_GET
def api_monitor_pings(request, slug: str):
    monitor = get_object_or_404(Monitor, slug=slug)
    rows = [
        {
            "id": p.id,
            "kind": p.kind,
            "remote_addr": p.remote_addr,
            "duration_ms": p.duration_ms,
            "created_at": p.created_at.isoformat(),
        }
        for p in monitor.pings.all()[:50]
    ]
    return JsonResponse(rows, safe=False)


@require_http_methods(["GET", "POST"])
def dashboard(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if name:
            Monitor.objects.create(
                name=name,
                schedule_seconds=max(10, int(request.POST.get("schedule_seconds", 3600) or 3600)),
                grace_seconds=max(0, int(request.POST.get("grace_seconds", 300) or 300)),
            )
        return redirect("dashboard")

    monitors = list(Monitor.objects.all())
    incidents = list(Incident.objects.select_related("monitor").all()[:15])
    return render(
        request,
        "monitors/dashboard.html",
        {
            "monitors": monitors,
            "incidents": incidents,
            "base_url": request.build_absolute_uri("/").rstrip("/"),
        },
    )
