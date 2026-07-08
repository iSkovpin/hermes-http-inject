# Справочник по конфигурации

[English](CONFIG.md) | **Русский**

## Включение (нужны оба)

`http-inject` — user-плагин, поэтому включается на двух уровнях:

```yaml
# ~/.hermes/config.yaml
plugins:
  enabled:
    - http-inject          # ДЕФИС — ключ плагина/манифеста

platforms:
  http_inject:             # ПОДЧЁРКИВАНИЕ — имя платформы
    enabled: true
    extra:
      host: 127.0.0.1
      port: 8643
```

`hermes plugins enable http-inject` управляет записью `plugins.enabled` за вас; блок
`platforms.http_inject` редактируется вручную.

## Настройки

Каждая настройка может задаваться переменной окружения (в `~/.hermes/.env`) или, для host/port, блоком
`platforms.http_inject.extra`. При наличии обоих побеждает env-переменная.

| Настройка | Источник | По умолчанию | Примечания |
|---|---|---|---|
| `API_SERVER_KEY` | env (`~/.hermes/.env`) | — (**обязательно**) | Bearer-токен, сравнение constant-time. Если пусто — авторизация открыта (только для тестов/несвязанных сетапов). |
| `HTTP_INJECT_HOST` | env или `extra.host` | `127.0.0.1` | Держите на loopback; открывайте через обратный прокси. |
| `HTTP_INJECT_PORT` | env или `extra.port` | `8643` | Порт listener'а для `POST /api/messages`. |
| `API_SERVER_MESSAGES_RATE_LIMIT_PER_MINUTE` | env | `0` (выкл) | Простой лимит по «скользящему окну» в минуту; `429` при превышении. |
| `HTTP_INJECT_MAX_BODY_BYTES` | env или `extra.max_body_bytes` | `262144` (256 KiB) | Максимальный размер тела запроса; при превышении — `413`. |

## Поля тела запроса

| Поле | Тип | По умолчанию | Примечания |
|---|---|---|---|
| `text` | string | — (**обязательно**) | Текст сообщения. |
| `platform` | string | `telegram` | Должна быть платформой, которая сейчас подключена в gateway. |
| `chat_id` | string | home-канал платформы | Целевой чат. Обязателен, если у платформы нет home-канала. |
| `user_id` | string | первый из `TELEGRAM_ALLOWED_USERS` (Telegram) иначе `chat_id` | Задаёт изоляцию по пользователю + гейт авторизации платформы. |
| `user_name` | string | `API injection` | Отображаемое имя в синтетическом источнике. |
| `chat_type` | string | `dm` | `dm` \| `group` \| `channel` \| `thread`. |
| `thread_id` (алиас: `message_thread_id`) | string | — | Тема форума / тред. |
| `publish` | bool | `true` | Если true, видимая копия отправляется в чат до обработки. |
| `internal` | bool | `false` | Помечает синтетическое событие как внутреннее. |

## Ответы

| Код | Значение |
|---|---|
| `202` | Принято — инжектировано в pipeline. |
| `400` | Плохой JSON / нет `text` / нет `chat_id` / неподдерживаемая платформа. |
| `401` | Нет или неверный Bearer-токен. |
| `429` | Превышен rate limit. |
| `502` | Публикация в целевую платформу не удалась. |
| `503` | Недоступен gateway runner или целевая платформа. |

## Секреты

Никогда не коммитьте `API_SERVER_KEY` или `.env`. При smoke-тестах сорсите без вывода в консоль:
`set -a; . ~/.hermes/.env; set +a`, затем используйте `"$API_SERVER_KEY"`.
