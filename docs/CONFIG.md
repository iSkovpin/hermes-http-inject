# Configuration reference

**English** | [Русский](CONFIG.ru.md)

## Enablement (both required)

`http-inject` is a user plugin, so it is opt-in on two levels:

```yaml
# ~/.hermes/config.yaml
plugins:
  enabled:
    - http-inject          # HYPHEN — the plugin/manifest key

platforms:
  http_inject:             # UNDERSCORE — the platform name
    enabled: true
    extra:
      host: 127.0.0.1
      port: 8643
```

`hermes plugins enable http-inject` manages the `plugins.enabled` entry for you; the
`platforms.http_inject` block is edited manually.

## Settings

Each setting can come from an environment variable (in `~/.hermes/.env`) or, for host/port, from the
`platforms.http_inject.extra` block. The env var wins when both are set.

| Setting | Source | Default | Notes |
|---|---|---|---|
| `API_SERVER_KEY` | env (`~/.hermes/.env`) | — (**required**) | Bearer token checked with a constant-time compare. When empty, auth is open (test/unwired only). |
| `HTTP_INJECT_HOST` | env, or `extra.host` | `127.0.0.1` | Keep on loopback; expose via a reverse proxy. |
| `HTTP_INJECT_PORT` | env, or `extra.port` | `8643` | Listener port for `POST /api/messages`. |
| `API_SERVER_MESSAGES_RATE_LIMIT_PER_MINUTE` | env | `0` (disabled) | Simple sliding-window per-minute cap; `429` when exceeded. |
| `HTTP_INJECT_MAX_BODY_BYTES` | env, or `extra.max_body_bytes` | `262144` (256 KiB) | Max request body size; larger bodies get `413`. |

## Request body fields

| Field | Type | Default | Notes |
|---|---|---|---|
| `text` | string | — (**required**) | The message text. |
| `platform` | string | `telegram` | Must be a platform the gateway currently has connected. |
| `chat_id` | string | platform home channel | Target chat. Required if the platform has no home channel. |
| `user_id` | string | first `TELEGRAM_ALLOWED_USERS` (Telegram) else `chat_id` | Drives per-user session isolation + the platform authorization gate. |
| `user_name` | string | `API injection` | Display name recorded on the synthetic source. |
| `chat_type` | string | `dm` | `dm` \| `group` \| `channel` \| `thread`. |
| `thread_id` (alias: `message_thread_id`) | string | — | Forum topic / thread. |
| `publish` | bool | `true` | If true, a visible copy is sent to the chat before processing. |
| `internal` | bool | `false` | Marks the synthetic event as internal. |

## Responses

| Code | Meaning |
|---|---|
| `202` | Accepted — injected into the pipeline. |
| `400` | Bad JSON / missing `text` / missing `chat_id` / unsupported platform. |
| `401` | Missing or invalid Bearer token. |
| `429` | Rate limit exceeded. |
| `502` | Publish to the target platform failed. |
| `503` | Gateway runner or target platform not available. |

## Secrets

Never commit `API_SERVER_KEY` or `.env`. When smoke-testing, source it without echoing:
`set -a; . ~/.hermes/.env; set +a` then use `"$API_SERVER_KEY"`.
