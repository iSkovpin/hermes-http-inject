<!-- Language: **English** | [Русский](README.ru.md) -->

# hermes-http-inject

**English** | [Русский](README.ru.md)

A [Hermes Agent](https://github.com/NousResearch/hermes-agent) **platform plugin** that turns an
authenticated HTTP `POST /api/messages` into a real inbound gateway message. The posted text is
injected as a synthetic `MessageEvent` into the **live gateway pipeline** (default: Telegram), so the
agent processes it and replies exactly like a message a user actually sent — commands, per-user
session selection, tool approvals and reply delivery all behave identically.

It is the out-of-core successor to Hermes' former in-core `POST /api/messages` endpoint, packaged as a
standalone plugin with **zero core patches**.

```
HTTP client (iPhone Shortcut, curl, cron, …)
        │  POST /api/messages  (Authorization: Bearer $API_SERVER_KEY)
        ▼
   nginx (public HTTPS, optional)
        │  proxy_pass
        ▼
   http_inject listener  127.0.0.1:8643
        │  synthetic MessageEvent → handle_message()
        ▼
   Hermes gateway pipeline  ──►  Telegram / tools / reply
```

## Features

- **Real pipeline injection** — same behavior as a genuine inbound message (not an isolated agent run).
- **Multi-user aware** — `user_id` / `chat_id` / `chat_type` / `thread_id` from the request flow into
  the synthetic `SessionSource`, so Hermes' `build_session_key` isolates long-term context per
  user/chat automatically. See [`docs/MULTIUSER.md`](docs/MULTIUSER.md).
- **Zero core patches** — a runtime platform plugin; the `Platform` enum resolves `http_inject`
  dynamically. Update Hermes freely.
- **Auth + rate limit** — Bearer token (`API_SERVER_KEY`) and an optional per-minute cap.
- **Ingress-only & safe by default** — binds `127.0.0.1`; front it with TLS.

## Requirements

- A running Hermes Agent gateway.
- The Hermes `messaging` extra (provides `aiohttp`). The plugin imports `aiohttp` lazily and disables
  itself with a clear log if it's missing, so discovery never breaks.
- `API_SERVER_KEY` set in `~/.hermes/.env`.

## Quick start

```bash
# 1. Install from GitHub
hermes plugins install iSkovpin/hermes-http-inject

# 2. Enable (note: HYPHEN)
hermes plugins enable http-inject

# 3. Configure ~/.hermes/config.yaml (note: UNDERSCORE) — see examples/config.snippet.yaml
#    platforms.http_inject.enabled: true  + extra.host/port
#    and ensure API_SERVER_KEY is in ~/.hermes/.env

# 4. Restart the gateway, then smoke-test
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}'  # → 401
```

Detailed steps: [`docs/INSTALL.md`](docs/INSTALL.md).

> **Two identifiers, don't mix them up:** the plugin/enable key and install directory is
> **`http-inject`** (hyphen, from the manifest `name`); the platform name and the `platforms.*` config
> block is **`http_inject`** (underscore). Enabling requires **both** `plugins.enabled: [http-inject]`
> **and** a `platforms.http_inject` block.

## Configuration

| Env / config | Default | Purpose |
|---|---|---|
| `API_SERVER_KEY` (env) | — (required) | Bearer token for `POST /api/messages` |
| `HTTP_INJECT_HOST` (env) or `platforms.http_inject.extra.host` | `127.0.0.1` | Listen host |
| `HTTP_INJECT_PORT` (env) or `platforms.http_inject.extra.port` | `8643` | Listen port |
| `API_SERVER_MESSAGES_RATE_LIMIT_PER_MINUTE` (env) | `0` (off) | Per-minute request cap |
| `HTTP_INJECT_MAX_BODY_BYTES` (env) or `platforms.http_inject.extra.max_body_bytes` | `262144` (256 KiB) | Max request body size (`413` if exceeded) |

Full reference: [`docs/CONFIG.md`](docs/CONFIG.md).

## Request body

```json
{
  "platform": "telegram",
  "text": "…",
  "chat_id": "…",
  "user_id": "…",
  "user_name": "iPhone Shortcuts",
  "chat_type": "dm",
  "thread_id": "…",
  "publish": true,
  "internal": false
}
```

- `chat_id` defaults to the target platform's home channel if omitted.
- `user_id` defaults to a configured allowed user (e.g. first `TELEGRAM_ALLOWED_USERS`) so the owner's
  own injects pass the platform authorization gate; pass a real authorized id for other users.
- Responses: `202` accepted · `400` bad request / unsupported platform · `401` bad token ·
  `429` rate limited · `502`/`503` publish/gateway unavailable.

## Usage

- **curl / any HTTP client** — see the Quick start and [`docs/CONFIG.md`](docs/CONFIG.md).
- **iPhone Shortcuts** — [`docs/IPHONE_SHORTCUTS.md`](docs/IPHONE_SHORTCUTS.md) +
  [`examples/ios-shortcuts/`](examples/ios-shortcuts/).
- **Public HTTPS via nginx** — [`docs/NGINX.md`](docs/NGINX.md) +
  [`examples/nginx-location.conf`](examples/nginx-location.conf).

## Security

- Ingress-only: the adapter never sends outbound messages; it only injects.
- Always require `API_SERVER_KEY`; requests without a valid Bearer token get `401`.
- Bind to `127.0.0.1` and terminate TLS in a reverse proxy — **never expose 8643 directly**.
- Injected messages still pass through the target platform's authorization gate, so an unknown
  `user_id` is rejected by the gateway (by design).

## Tests

```bash
python -m pytest -q     # expects 15 passed; requires a Hermes install on the path — see docs/INSTALL.md
```

## Uninstall

```bash
hermes plugins disable http-inject   # or remove from plugins.enabled
hermes plugins remove http-inject
# then drop the platforms.http_inject block from config.yaml and restart
```

## License

[MIT](LICENSE) © 2026 Ivan Skovpin.
