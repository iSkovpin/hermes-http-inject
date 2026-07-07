# Публичный HTTPS через nginx

[English](NGINX.md) | **Русский**

Плагин слушает `127.0.0.1:8643` и не должен быть открыт напрямую. Чтобы обращаться к нему по HTTPS
(например, из iPhone Shortcuts), терминируйте TLS в nginx и проксируйте `/api/messages` на listener.

## 1. Добавьте location-блок

Вставьте [`../examples/nginx-location.conf`](../examples/nginx-location.conf) в TLS-`server { … }`,
обслуживающий ваш хост (замените `your-server.example.com` и порт на свои):

```nginx
server {
    listen 8443 ssl;
    server_name your-server.example.com;

    # ... ваши ssl_certificate / ssl_certificate_key ...

    location = /api/messages {
        proxy_pass http://127.0.0.1:8643/api/messages;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        client_max_body_size 1m;
    }
}
```

## 2. Проверьте и перезагрузите

```bash
sudo nginx -t && sudo systemctl reload nginx
```

## 3. Проверьте публичный endpoint

```bash
# без токена → 401 (и TLS валиден)
curl -sS -o /dev/null -w 'http=%{http_code} ssl=%{ssl_verify_result}\n' \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}' \
  'https://your-server.example.com:8443/api/messages'          # → http=401 ssl=0

# с токеном, неподдерживаемая платформа → 400
set -a; . ~/.hermes/.env; set +a
curl -sS -o /dev/null -w '%{http_code}\n' \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"text":"x","platform":"unsupported","chat_id":"1"}' \
  'https://your-server.example.com:8443/api/messages'          # → 400
```

## Заметки

- Держите `HTTP_INJECT_HOST=127.0.0.1`. Только nginx должен достигать 8643.
- Авторизацию обеспечивает сам плагин (`API_SERVER_KEY`); nginx лишь проксирует. При желании добавьте
  на уровне nginx IP allow-list или дополнительный rate limit.
- `proxy_read_timeout` щедрый, потому что инъектированное сообщение может запустить долгий ход агента.
