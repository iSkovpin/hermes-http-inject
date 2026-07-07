# Public HTTPS via nginx

**English** | [Русский](NGINX.ru.md)

The plugin listens on `127.0.0.1:8643` and must not be exposed directly. To reach it over HTTPS (e.g.
from iPhone Shortcuts), terminate TLS in nginx and proxy `/api/messages` to the listener.

## 1. Add the location block

Add [`../examples/nginx-location.conf`](../examples/nginx-location.conf) into the TLS `server { … }`
that serves your host (replace `your-server.example.com` and the listen port with your own):

```nginx
server {
    listen 8443 ssl;
    server_name your-server.example.com;

    # ... your ssl_certificate / ssl_certificate_key ...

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

## 2. Test and reload

```bash
sudo nginx -t && sudo systemctl reload nginx
```

## 3. Verify the public endpoint

```bash
# no token → 401 (and TLS verifies)
curl -sS -o /dev/null -w 'http=%{http_code} ssl=%{ssl_verify_result}\n' \
  -H 'Content-Type: application/json' --data '{"text":"x","platform":"telegram","chat_id":"1"}' \
  'https://your-server.example.com:8443/api/messages'          # → http=401 ssl=0

# with token, unsupported platform → 400
set -a; . ~/.hermes/.env; set +a
curl -sS -o /dev/null -w '%{http_code}\n' \
  -H "Authorization: Bearer ${API_SERVER_KEY}" -H 'Content-Type: application/json' \
  --data '{"text":"x","platform":"unsupported","chat_id":"1"}' \
  'https://your-server.example.com:8443/api/messages'          # → 400
```

## Notes

- Keep `HTTP_INJECT_HOST=127.0.0.1`. nginx is the only thing that should reach 8643.
- Auth is enforced by the plugin itself (`API_SERVER_KEY`); nginx just proxies. You may add IP
  allow-listing or extra rate limiting at the nginx layer if desired.
- `proxy_read_timeout` is generous because an injected message can trigger a long agent turn.
