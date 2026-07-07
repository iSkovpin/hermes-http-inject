# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/) and this project adheres to
[Semantic Versioning](https://semver.org/).

## [0.1.0] — 2026-07-07

Initial release. Extracted from the Hermes Agent core as a standalone,
zero-core-patch platform plugin.

### Added
- `http_inject` gateway platform adapter: authenticated `POST /api/messages`
  injects a synthetic `MessageEvent` into the live gateway pipeline (default
  Telegram), processed exactly like a real inbound message.
- Multi-user awareness: `user_id` / `chat_id` / `chat_type` / `thread_id` from
  the request flow into the synthetic `SessionSource`, so Hermes'
  `build_session_key` isolates long-term context per user/chat.
- Bearer-token auth (`API_SERVER_KEY`), optional per-minute rate limit, and
  configurable listen host/port (default `127.0.0.1:8643`).
- Lazy `aiohttp` import + `check_requirements()` gate so plugin discovery
  degrades gracefully on installs without the Hermes `messaging` extra.
- Full bilingual (EN/RU) deployment documentation, nginx reverse-proxy example,
  iPhone Shortcuts recipes, and a unit-test suite.

### Notes
- Not carried over from the former in-core version: the `👤` publish prefix and
  the `/messages` / `/v1/messages` aliases (intentionally dropped).
- STT transcript echo is handled natively by Hermes (`stt_echo_transcripts`) and
  is out of scope for this plugin.
