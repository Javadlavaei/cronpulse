# cronpulse

Self-hosted cron heartbeat and background job monitor built with Django, SQLite, a minimalist dark status dashboard, and Webhook/Telegram alerting.

## Features

- Heartbeat endpoints: `/ping/<slug>/`, `/ping/<slug>/start`, `/ping/<slug>/fail`
- Automatic run duration measurement between `start` and `ok` pings
- Deadline checker opens incidents on missed schedules and auto-resolves on recovery
- Alert channels for generic Webhooks (optional Bearer token) and Telegram Bot API
- REST API for creating, listing, inspecting, and deleting monitors
- Dark-mode dashboard with copyable `curl` commands and recent incident log

## Run Locally

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Run the deadline watcher in a second terminal:

```bash
python manage.py check_deadlines --loop --interval 30
```

## Run with Docker

```bash
docker compose up --build
```

## Crontab Example

```cron
0 3 * * * /usr/local/bin/backup.sh && curl -fsS http://127.0.0.1:8000/ping/<slug>/
```

Or track duration and explicit failures:

```bash
curl -fsS http://127.0.0.1:8000/ping/<slug>/start
/usr/local/bin/backup.sh && curl -fsS http://127.0.0.1:8000/ping/<slug>/ || curl -fsS http://127.0.0.1:8000/ping/<slug>/fail
```

## Tests

```bash
pytest -v
```

## License

MIT
