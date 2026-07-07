# Multi-user behavior

**English** | [Русский](MULTIUSER.ru.md)

## Identity model

Every inject carries an identity that flows, unchanged, into the synthetic `SessionSource`:

| Request field | `SessionSource` field | Role |
|---|---|---|
| `platform` | `platform` | Which connected adapter delivers/replies. |
| `chat_id` | `chat_id` | The conversation. |
| `user_id` | `user_id` | The participant. |
| `chat_type` | `chat_type` | `dm` / `group` / `channel` / `thread`. |
| `thread_id` | `thread_id` | Forum topic / thread. |

## Isolation comes from Hermes, not this plugin

Because the injected event is a normal `MessageEvent`, Hermes' own
`gateway.session.build_session_key(source)` decides the session key — the same logic every real inbound
message uses. With the gateway default `group_sessions_per_user: true`:

- **DMs** are keyed by `chat_id` → each private conversation has its own long-term context.
- **Groups/channels** are keyed by the participant `user_id` → different users don't mix context.

So **different users injected with distinct `user_id`/`chat_id` get distinct session keys and do not
share long-term memory** — you don't have to do anything extra. (The plugin's test suite asserts this
directly.)

## The authorization gate

Injected messages still pass through the **target platform's** authorization (e.g.
`TELEGRAM_ALLOWED_USERS`). A synthetic message with a `user_id` that isn't allowed is rejected by the
gateway with `Unauthorized user …` and the agent does not respond — by design.

Practical consequences:
- For the **owner's own** injects (iPhone Shortcuts, cron), omit `user_id`; it defaults to a configured
  allowed user so the message is authorized.
- To inject **on behalf of another user**, that user's `user_id` must be authorized on the platform.

## Auditing

Each accepted inject logs a secret-free line:
```
http_inject accepted message → platform=telegram session-source(user_id=… chat_id=… chat_type=…)
```
so you can confirm which identity/session key was used without exposing tokens.

## Roadmap: per-user context enrichment (not in v0.1.0)

Isolation ≠ enrichment. Loading a *per-user profile/notes* into the prompt is a separate concern. The
intended, still-out-of-core approach is an `llm_request` middleware plugin that maps the request's
`session_id` (which equals the gateway session key) to a canonical user key
(`telegram:<user_id>` for DMs, `telegram:<chat_id>:<user_id>` for group-scoped memory), loads a short
profile from a registry under `~/.hermes/users/`, and appends it to the prompt **tail** to avoid
breaking prompt caching. This is documented here as future work; `hermes-http-inject` v0.1.0 ships the
injection + isolation only.
