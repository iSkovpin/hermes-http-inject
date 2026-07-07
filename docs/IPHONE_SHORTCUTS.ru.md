# iPhone Shortcuts

[English](IPHONE_SHORTCUTS.md) | **Русский**

Отправляйте текст (или расшаренную ссылку/статью) с iOS прямо в агента и получайте ответ в Telegram.
Без кода — Shortcut просто POST'ит JSON на публичный endpoint.

## Пререквизиты

- Настроен публичный HTTPS-endpoint (см. [`NGINX.ru.md`](NGINX.ru.md)).
- У вас есть `API_SERVER_KEY`.

## Собрать Shortcut

1. **Приложение «Команды» → + → Добавить действие → «Получить содержимое URL».**
2. **URL:** `https://your-server.example.com:8443/api/messages`
3. **Метод:** `POST`
4. **Заголовки:**
   - `Authorization` = `Bearer YOUR_API_SERVER_KEY`
   - `Content-Type` = `application/json`
5. **Тело запроса:** `JSON` — соберите объект ниже (или «Текст» с сырым JSON и заголовком
   `Content-Type: application/json`).

### Тело capture / intake

См. [`../examples/ios-shortcuts/capture.json`](../examples/ios-shortcuts/capture.json):

```json
{
  "platform": "telegram",
  "publish": true,
  "user_name": "iPhone Shortcuts",
  "text": "Incoming capture from iPhone Shortcuts. Treat as capture/intake.\n\nPayload:\n- text: <shortcut text>\n- url: <shared url>\n- title: <page title>"
}
```

Проложите переменные Shortcut (Ввод / Расшаренный URL / Текст) в поле `text`.

### Тело ask

См. [`../examples/ios-shortcuts/ask.json`](../examples/ios-shortcuts/ask.json):

```json
{
  "platform": "telegram",
  "publish": true,
  "user_name": "iPhone Shortcuts",
  "text": "Question from iPhone Shortcuts:\n\n<your question here>"
}
```

## Заметки

- Не указывайте `user_id`, чтобы он дефолтнулся в id разрешённого владельца — иначе гейт авторизации
  gateway отклонит неизвестного пользователя (см. [`MULTIUSER.ru.md`](MULTIUSER.ru.md)).
- `publish: true` отправляет видимую копию в чат до обработки агентом; поставьте `false` для тихой
  инъекции.
- Добавьте Shortcut на домашний экран или в меню «Поделиться», чтобы захватывать URL/текст из любого
  приложения.
