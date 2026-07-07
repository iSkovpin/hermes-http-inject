# iPhone Shortcuts

**English** | [Русский](IPHONE_SHORTCUTS.ru.md)

Send text (or a shared URL/article) from iOS straight into your agent, and get the reply in Telegram.
No extra code — the Shortcut just POSTs JSON to the public endpoint.

## Prerequisites

- The public HTTPS endpoint is set up (see [`NGINX.md`](NGINX.md)).
- You have your `API_SERVER_KEY`.

## Build the Shortcut

1. **Shortcuts app → + → Add Action → “Get Contents of URL”.**
2. **URL:** `https://your-server.example.com:8443/api/messages`
3. **Method:** `POST`
4. **Headers:**
   - `Authorization` = `Bearer YOUR_API_SERVER_KEY`
   - `Content-Type` = `application/json`
5. **Request Body:** `JSON` — build the object below (or use “Text” with the raw JSON and a
   `Content-Type: application/json` header).

### Capture / intake body

See [`../examples/ios-shortcuts/capture.json`](../examples/ios-shortcuts/capture.json):

```json
{
  "platform": "telegram",
  "publish": true,
  "user_name": "iPhone Shortcuts",
  "text": "Incoming capture from iPhone Shortcuts. Treat as capture/intake.\n\nPayload:\n- text: <shortcut text>\n- url: <shared url>\n- title: <page title>"
}
```

Wire the Shortcut’s variables (Shortcut Input / Shared URL / Text) into the `text` field.

### Ask body

See [`../examples/ios-shortcuts/ask.json`](../examples/ios-shortcuts/ask.json):

```json
{
  "platform": "telegram",
  "publish": true,
  "user_name": "iPhone Shortcuts",
  "text": "Question from iPhone Shortcuts:\n\n<your question here>"
}
```

## Notes

- Omit `user_id` so it defaults to your allowed owner id — otherwise the gateway’s authorization gate
  rejects an unknown user (see [`MULTIUSER.md`](MULTIUSER.md)).
- `publish: true` posts a visible copy into the chat before the agent processes it; set `false` for a
  quiet inject.
- Add the Shortcut to your Home Screen or the Share Sheet to capture URLs/text from any app.
