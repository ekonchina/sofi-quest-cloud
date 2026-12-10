"""Connect a running Mac console to a dedicated phone gateway over HTTPS."""
import base64
import http.client
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 8 * 1024 * 1024
REQUEST_HEADERS = {'Cookie', 'Origin', 'Content-Type', 'Range'}
RESPONSE_HEADERS = {'Content-Type', 'Set-Cookie', 'Content-Security-Policy', 'X-Content-Type-Options',
                    'Referrer-Policy', 'Cache-Control', 'Content-Range', 'Accept-Ranges'}


def process_request(request, public_host, port=8788):
    path = request.get('path', '')
    method = request.get('method', '')
    if method not in ('GET', 'POST') or not path.startswith('/') or path.startswith('//'):
        raise ValueError('Недопустимый запрос пульта.')
    raw = base64.b64decode(request.get('body', ''), validate=True)
    if len(raw) > MAX_BYTES:
        raise ValueError('Слишком большой запрос.')
    headers = {k:v for k,v in request.get('headers', {}).items() if k in REQUEST_HEADERS and isinstance(v, str)}
    headers['Host'] = public_host
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=40)
    try:
        connection.request(method, path, body=raw if method == 'POST' else None, headers=headers)
        response = connection.getresponse()
        payload = response.read(MAX_BYTES + 1)
        if len(payload) > MAX_BYTES:
            raise ValueError('Слишком большой ответ.')
        return {'status':response.status, 'body':base64.b64encode(payload).decode(),
                'headers':{name:value for name,value in response.getheaders() if name in RESPONSE_HEADERS}}
    finally:
        connection.close()


def worker(origin, secret):
    public_host = urlsplit(origin).netloc
    headers = {'Authorization':'Bearer '+secret, 'Content-Type':'application/json'}

    def post(path, data, timeout):
        payload = json.dumps(data).encode()
        request = urllib.request.Request(origin + path, data=payload, headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)

    while True:
        try:
            job = post('/bridge/pull', {}, 25)
            if not job:
                continue
            try:
                result = process_request(job['request'], public_host)
            except Exception:
                result = {'status':503, 'headers':{'Content-Type':'application/json'},
                          'body':base64.b64encode(b'{"error":"Console unavailable"}').decode()}
            post('/bridge/reply', {'id':job['id'], 'response':result}, 20)
        except (OSError, ValueError, urllib.error.URLError):
            time.sleep(5)


def main():
    config_file = Path(__file__).resolve().parent.parent / '.runtime' / 'phone-bridge.json'
    config = json.loads(config_file.read_text()) if config_file.exists() else {}
    origin = os.environ.get('QUEST_PHONE_GATEWAY', config.get('origin', '')).rstrip('/')
    parsed = urlsplit(origin)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.path or parsed.query or parsed.fragment:
        raise ValueError('Нужен HTTPS-адрес пульта.')
    secret = os.environ.get('QUEST_PHONE_BRIDGE_SECRET', config.get('secret', ''))
    if len(secret) < 32:
        raise ValueError('Секрет соединения слишком короткий.')
    threads = [threading.Thread(target=worker, args=(origin, secret), daemon=True) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


if __name__ == '__main__':
    main()
