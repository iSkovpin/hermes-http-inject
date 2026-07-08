# Установка

[English](INSTALL.md) | **Русский**

## Пререквизиты

- Запущенный gateway Hermes Agent, который вы можете перезапустить.
- Установленный extra `messaging` в Hermes (даёт `aiohttp`). Если его нет, плагин пишет предупреждение и
  остаётся выключенным — discovery при этом работает.
- `API_SERVER_KEY` в `~/.hermes/.env` (тот же Bearer-токен, что и у core API server).

> **Два идентификатора:** ключ enable/install = **`http-inject`** (дефис); платформа и блок конфига =
> **`http_inject`** (подчёркивание).

## Вариант A — установка с GitHub (рекомендуется)

```bash
hermes plugins install iSkovpin/hermes-http-inject
```

Клонирует репо в `~/.hermes/plugins/http-inject/` и рендерит `after-install.md`.

## Вариант B — ручное копирование

```bash
git clone https://github.com/iSkovpin/hermes-http-inject.git
cp -r hermes-http-inject ~/.hermes/plugins/http-inject
# имя установленного каталога должно быть "http-inject"
```

## Включение

```bash
hermes plugins enable http-inject
```

(равнозначно добавлению `http-inject` в `plugins.enabled` в `~/.hermes/config.yaml`.)

## Настройка

Добавьте блок платформы в `~/.hermes/config.yaml` (см. [`../examples/config.snippet.yaml`](../examples/config.snippet.yaml)):

```yaml
platforms:
  http_inject:
    enabled: true
    extra:
      host: 127.0.0.1
      port: 8643
```

Убедитесь, что `API_SERVER_KEY` есть в `~/.hermes/.env`. Все опции — в [`CONFIG.ru.md`](CONFIG.ru.md).

## Перезапуск и проверка

```bash
systemctl --user restart hermes-gateway.service     # или ваш способ запуска gateway

# listener должен подняться
ss -ltnp | grep 8643

# smoke-тесты
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}'   # → 401

set -a; . ~/.hermes/.env; set +a
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"text":"x","platform":"unsupported","chat_id":"1"}'                                    # → 400
```

Реальная инъекция в Telegram от владельца (агент должен ответить):

```bash
set -a; . ~/.hermes/.env; set +a
curl -s -w '\n%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"platform":"telegram","text":"Тест после установки. Ответь одним словом: ок."}'         # → 202 + ответ
```

Для публичного HTTPS-доступа — [`NGINX.ru.md`](NGINX.ru.md).

## Удаление

```bash
hermes plugins disable http-inject
hermes plugins remove http-inject
# уберите блок platforms.http_inject из config.yaml, затем перезапустите
```

## Разработка / запуск тестов

Тесты импортируют `gateway.*`, поэтому нужен установленный Hermes на path. Используйте изолированный venv:

```bash
python3.11 -m venv /tmp/hi-venv
/tmp/hi-venv/bin/pip install -e /path/to/hermes-agent aiohttp pytest pytest-asyncio
cd /path/to/hermes-http-inject
/tmp/hi-venv/bin/python -m pytest -q      # → 15 passed
```

`pyproject.toml` задаёт `asyncio_mode = auto` и `--import-mode=importlib`; `tests/conftest.py` грузит
`adapter.py` из корня репо.
