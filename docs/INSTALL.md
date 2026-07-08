# Installation

**English** | [Русский](INSTALL.ru.md)

## Prerequisites

- A running Hermes Agent gateway you can restart.
- The Hermes `messaging` extra installed (provides `aiohttp`). If it's missing, the plugin logs a
  warning and stays disabled — discovery still works.
- `API_SERVER_KEY` set in `~/.hermes/.env` (the same Bearer token the core API server uses).

> **Two identifiers:** enable/install key = **`http-inject`** (hyphen); platform + config block =
> **`http_inject`** (underscore).

## Option A — install from GitHub (recommended)

```bash
hermes plugins install iSkovpin/hermes-http-inject
```

This clones the repo into `~/.hermes/plugins/http-inject/` and renders `after-install.md`.

## Option B — manual copy

```bash
git clone https://github.com/iSkovpin/hermes-http-inject.git
cp -r hermes-http-inject ~/.hermes/plugins/http-inject
# the installed directory name must be "http-inject"
```

## Enable

```bash
hermes plugins enable http-inject
```

(equivalently, add `http-inject` to `plugins.enabled` in `~/.hermes/config.yaml`.)

## Configure

Add the platform block to `~/.hermes/config.yaml` (see [`../examples/config.snippet.yaml`](../examples/config.snippet.yaml)):

```yaml
platforms:
  http_inject:
    enabled: true
    extra:
      host: 127.0.0.1
      port: 8643
```

Ensure `API_SERVER_KEY` is present in `~/.hermes/.env`. See [`CONFIG.md`](CONFIG.md) for all options.

## Restart & verify

```bash
systemctl --user restart hermes-gateway.service     # or your own gateway launcher

# the listener should be up
ss -ltnp | grep 8643

# smoke tests
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}'   # → 401

set -a; . ~/.hermes/.env; set +a
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"text":"x","platform":"unsupported","chat_id":"1"}'                                    # → 400
```

A real, owner-authorized Telegram inject (agent should reply):

```bash
set -a; . ~/.hermes/.env; set +a
curl -s -w '\n%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"platform":"telegram","text":"Test after install. Reply with one word: ok."}'          # → 202 + reply
```

For public HTTPS access, continue with [`NGINX.md`](NGINX.md).

## Uninstall

```bash
hermes plugins disable http-inject
hermes plugins remove http-inject
# remove the platforms.http_inject block from config.yaml, then restart
```

## Development / running the tests

The tests import `gateway.*`, so they need a Hermes install on the path. Use an isolated venv:

```bash
python3.11 -m venv /tmp/hi-venv
/tmp/hi-venv/bin/pip install -e /path/to/hermes-agent aiohttp pytest pytest-asyncio
cd /path/to/hermes-http-inject
/tmp/hi-venv/bin/python -m pytest -q      # → 15 passed
```

`pyproject.toml` sets `asyncio_mode = auto` and `--import-mode=importlib`; `tests/conftest.py` loads
`adapter.py` from the repo root.
