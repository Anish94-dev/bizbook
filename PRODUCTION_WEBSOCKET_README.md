# WebSocket (Channels) Production Notes

This app uses Django Channels with a Redis channel layer for real-time engagement updates.

## Required environment variables

- SECRET_KEY: your Django secret
- DEBUG: set to `False` in production
- REDIS_URL: e.g. `redis://redis:6379/0` (also used for cache and Celery unless you override)
- CELERY_BROKER_URL (optional): defaults to REDIS_URL
- CELERY_RESULT_BACKEND (optional): defaults to REDIS_URL

## ASGI server

- Use an ASGI server in production (e.g., `daphne` or `uvicorn[standard]`). Gunicorn alone is WSGI-only.
- Example (uvicorn):

  ```bash
  uvicorn bizbook_platform.asgi:application --host 0.0.0.0 --port 8000 --workers 2
  ```

  For multiple workers with Redis channel layer, configure sticky sessions at the proxy if you use session auth.

## Reverse proxy (Nginx) WebSocket config

- Ensure `Upgrade` and `Connection` headers are forwarded for WebSockets:

  ```nginx
  proxy_set_header Upgrade $http_upgrade;
  proxy_set_header Connection "upgrade";
  proxy_http_version 1.1;
  proxy_read_timeout 60s;
  proxy_send_timeout 60s;
  ```

- Route `/ws/` paths directly to the ASGI upstream.

## Redis

- Provide `REDIS_URL`. The app will use it for Channels, cache (db 1), and Celery by default.
- Ensure Redis is reachable from app pods/hosts and secured appropriately.

## Security considerations

- `DEBUG=False`, proper `ALLOWED_HOSTS` configured.
- CSRF and Session cookies should have `Secure` and `HttpOnly` in production behind HTTPS.
- If using session authentication for WebSockets, run the ASGI server behind a proxy that preserves cookies and use TLS.

## Health / resilience

- Client auto-reconnect uses exponential backoff and heartbeats (ping/pong every 15s).
- Server caps subscription groups per connection for safety.

## Deployment checklist

- Migrate the database
- Collect static assets (if using WhiteNoise or external storage)
- Start ASGI server (daphne/uvicorn)
- Start workers (Celery) if needed
- Provision Redis and set `REDIS_URL`
- Configure Nginx or your load balancer for WebSockets
