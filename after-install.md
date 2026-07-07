# ✅ http-inject installed

Two more steps and it's live. **Note the two identifiers:** the plugin/enable key
is **`http-inject`** (hyphen); the platform + config block is **`http_inject`**
(underscore).

### 1. Enable the plugin
```bash
hermes plugins enable http-inject
```

### 2. Configure the platform + secret
Add to `~/.hermes/config.yaml`:
```yaml
platforms:
  http_inject:
    enabled: true
    extra:
      host: 127.0.0.1
      port: 8643
```
Ensure `API_SERVER_KEY` is set in `~/.hermes/.env` (the same key the core API
server uses).

### 3. Restart the gateway
```bash
systemctl --user restart hermes-gateway.service   # or however you run the gateway
```

### 4. Smoke test (local)
```bash
# unauthenticated → 401
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}'

# authenticated, unsupported platform → 400
set -a; . ~/.hermes/.env; set +a
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"text":"x","platform":"unsupported","chat_id":"1"}'
```

### 5. Public access (optional)
To reach it over HTTPS, put a reverse proxy in front — see **`docs/NGINX.md`**.
Never expose port 8643 directly.

Full docs: `README.md`, `docs/INSTALL.md`, `docs/CONFIG.md`, `docs/MULTIUSER.md`.

---

# ✅ http-inject установлен

Осталось два шага. **Обратите внимание на два идентификатора:** ключ
плагина/enable — **`http-inject`** (дефис); платформа и блок конфига —
**`http_inject`** (подчёркивание).

### 1. Включить плагин
```bash
hermes plugins enable http-inject
```

### 2. Настроить платформу + секрет
Добавьте в `~/.hermes/config.yaml`:
```yaml
platforms:
  http_inject:
    enabled: true
    extra:
      host: 127.0.0.1
      port: 8643
```
Убедитесь, что `API_SERVER_KEY` есть в `~/.hermes/.env` (тот же ключ, что и у
core API server).

### 3. Перезапустить gateway
```bash
systemctl --user restart hermes-gateway.service   # или как вы запускаете gateway
```

### 4. Smoke-тест (локально)
```bash
# без токена → 401
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}'

# с токеном, неподдерживаемая платформа → 400
set -a; . ~/.hermes/.env; set +a
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8643/api/messages \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"text":"x","platform":"unsupported","chat_id":"1"}'
```

### 5. Публичный доступ (опционально)
Чтобы открыть по HTTPS, поставьте обратный прокси — см. **`docs/NGINX.md`**.
Никогда не открывайте порт 8643 напрямую.

Полная документация: `README.md`, `docs/INSTALL.md`, `docs/CONFIG.md`, `docs/MULTIUSER.md`.
