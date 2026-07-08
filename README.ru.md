<!-- Язык: [English](README.md) | **Русский** -->

# hermes-http-inject

[English](README.md) | **Русский**

**Platform-плагин** для [Hermes Agent](https://github.com/NousResearch/hermes-agent), который
превращает аутентифицированный HTTP `POST /api/messages` в настоящее входящее сообщение gateway.
Отправленный текст инжектится как синтетический `MessageEvent` в **живой gateway-pipeline** (по
умолчанию Telegram), поэтому агент обрабатывает его и отвечает точно так же, как на реальное
сообщение пользователя — команды, выбор пользовательской сессии, аппрувы инструментов и доставка
ответа работают идентично.

Это внешний преемник бывшего in-core эндпоинта Hermes `POST /api/messages`, оформленный как
отдельный плагин с **нулём патчей ядра**.

```
HTTP-клиент (iPhone Shortcut, curl, cron, …)
        │  POST /api/messages  (Authorization: Bearer $API_SERVER_KEY)
        ▼
   nginx (публичный HTTPS, опционально)
        │  proxy_pass
        ▼
   http_inject listener  127.0.0.1:8643
        │  синтетический MessageEvent → handle_message()
        ▼
   Hermes gateway pipeline  ──►  Telegram / инструменты / ответ
```

## Возможности

- **Инъекция в реальный pipeline** — поведение как у настоящего входящего сообщения (а не изолированный
  прогон агента).
- **Multi-user** — `user_id` / `chat_id` / `chat_type` / `thread_id` из запроса попадают в
  синтетический `SessionSource`, поэтому `build_session_key` Hermes автоматически изолирует
  долговременный контекст по пользователю/чату. См. [`docs/MULTIUSER.ru.md`](docs/MULTIUSER.ru.md).
- **Ноль патчей ядра** — runtime platform-плагин; enum `Platform` резолвит `http_inject` динамически.
  Обновляйте Hermes свободно.
- **Auth + rate limit** — Bearer-токен (`API_SERVER_KEY`) и опциональный лимит в минуту.
- **Только вход, безопасно по умолчанию** — слушает `127.0.0.1`; прикрывайте TLS.

## Требования

- Запущенный gateway Hermes Agent.
- Extra `messaging` в Hermes (даёт `aiohttp`). Плагин импортирует `aiohttp` лениво и отключает себя с
  внятным логом, если его нет, — discovery не ломается.
- `API_SERVER_KEY` в `~/.hermes/.env`.

## Быстрый старт

```bash
# 1. Установка с GitHub
hermes plugins install iSkovpin/hermes-http-inject

# 2. Включение (внимание: ДЕФИС)
hermes plugins enable http-inject

# 3. Настройка ~/.hermes/config.yaml (внимание: ПОДЧЁРКИВАНИЕ) — см. examples/config.snippet.yaml
#    platforms.http_inject.enabled: true  + extra.host/port
#    и убедитесь, что API_SERVER_KEY есть в ~/.hermes/.env

# 4. Перезапустите gateway, затем smoke-тест
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}'  # → 401
```

Подробно: [`docs/INSTALL.ru.md`](docs/INSTALL.ru.md).

> **Два идентификатора, не путайте:** ключ плагина/enable и каталог установки — **`http-inject`**
> (дефис, из `name` манифеста); имя платформы и блок конфига `platforms.*` — **`http_inject`**
> (подчёркивание). Для включения нужны **оба**: `plugins.enabled: [http-inject]` **и** блок
> `platforms.http_inject`.

## Конфигурация

| Env / config | По умолчанию | Назначение |
|---|---|---|
| `API_SERVER_KEY` (env) | — (обязательно) | Bearer-токен для `POST /api/messages` |
| `HTTP_INJECT_HOST` (env) или `platforms.http_inject.extra.host` | `127.0.0.1` | Хост прослушивания |
| `HTTP_INJECT_PORT` (env) или `platforms.http_inject.extra.port` | `8643` | Порт прослушивания |
| `API_SERVER_MESSAGES_RATE_LIMIT_PER_MINUTE` (env) | `0` (выкл) | Лимит запросов в минуту |
| `HTTP_INJECT_MAX_BODY_BYTES` (env) или `platforms.http_inject.extra.max_body_bytes` | `262144` (256 KiB) | Макс. размер тела запроса (`413` при превышении) |

Полный справочник: [`docs/CONFIG.ru.md`](docs/CONFIG.ru.md).

## Тело запроса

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

- `chat_id` по умолчанию берётся из home-канала целевой платформы, если не указан.
- `user_id` по умолчанию = сконфигурированный разрешённый пользователь (напр. первый из
  `TELEGRAM_ALLOWED_USERS`), чтобы собственные инъекции владельца проходили гейт авторизации платформы;
  для других пользователей передавайте реальный разрешённый id.
- Ответы: `202` принято · `400` некорректный запрос / неподдерживаемая платформа · `401` неверный
  токен · `429` rate limit · `502`/`503` publish/gateway недоступен.

## Использование

- **curl / любой HTTP-клиент** — см. быстрый старт и [`docs/CONFIG.ru.md`](docs/CONFIG.ru.md).
- **iPhone Shortcuts** — [`docs/IPHONE_SHORTCUTS.ru.md`](docs/IPHONE_SHORTCUTS.ru.md) +
  [`examples/ios-shortcuts/`](examples/ios-shortcuts/).
- **Публичный HTTPS через nginx** — [`docs/NGINX.ru.md`](docs/NGINX.ru.md) +
  [`examples/nginx-location.conf`](examples/nginx-location.conf).

## Безопасность

- Только вход: адаптер не отправляет исходящие сообщения, только инжектит.
- Всегда требуйте `API_SERVER_KEY`; запросы без валидного Bearer-токена получают `401`.
- Слушайте `127.0.0.1` и терминируйте TLS в обратном прокси — **никогда не открывайте 8643 напрямую**.
- Инъектированные сообщения всё равно проходят гейт авторизации целевой платформы, поэтому неизвестный
  `user_id` отклоняется gateway (это by design).

## Тесты

```bash
python -m pytest -q     # ожидается 15 passed; нужен установленный Hermes на path — см. docs/INSTALL.ru.md
```

## Удаление

```bash
hermes plugins disable http-inject   # или удалить из plugins.enabled
hermes plugins remove http-inject
# затем уберите блок platforms.http_inject из config.yaml и перезапустите
```

## Лицензия

[MIT](LICENSE) © 2026 Ivan Skovpin.
