import argparse
from dataclasses import asdict
import hashlib
import hmac
import ipaddress
import os
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import urlsplit, unquote

from .voice_skill import StationSkill
from .bluetooth import StationAudio
from .brain import Brain
from .config import Config
from .content import Content
from .dialog import Dialog
from .store import Store, Conflict
from .transport import Transport
from .rehearsal import Rehearsal
from .preparation import Preparation
from .informant_note import FIRST_CONTACT
from .friends_gifts import OBSOLETE_AUDIO


class Application:
    def __init__(self, cfg, runner=None, transport=None):
        self.cfg = cfg
        self.runner_override = runner
        cfg.runtime.mkdir(parents=True, exist_ok=True)
        if cfg.cloud_mode:
            for name, env in [('sounds.json', 'QUEST_SOUNDS_JSON'),
                              ('scene-sounds.json', 'QUEST_SCENE_SOUNDS_JSON')]:
                raw = os.environ.get(env, '')
                source = cfg.root / 'deploy/cloud-assets' / name
                if not raw:
                    raw = source.read_text() if source.is_file() else ''
                if raw:
                    value = json.loads(raw)
                    if not isinstance(value, dict):
                        raise ValueError(env + ' должен содержать объект JSON.')
                    if name == 'scene-sounds.json' and os.environ.get(env) and source.is_file() and cfg.skill_id:
                        # Keep configured overrides and include new recordings for this same skill.
                        prefix = f'dialogs-upload/{cfg.skill_id}/'
                        bundled = json.loads(source.read_text())
                        for key, resource in bundled.items():
                            if resource.startswith(prefix):
                                value.setdefault(key, resource)
                    (cfg.runtime / name).write_text(json.dumps(value, ensure_ascii=False))
        self.content = Content(cfg.root, cfg.runtime)
        self.store = Store(cfg.runtime / "game.sqlite3")
        self.brain = Brain(cfg, self.store, self.content, runner)
        self.dialog = Dialog(cfg, self.store, self.content, self.brain)
        self.transport = transport or Transport(cfg)
        self.sessions = {}
        self.rate = {}
        self.auth_lock = threading.Lock()
        self.state_lock = threading.Lock()
        self.transport_lock = threading.Lock()
        self.rehearsal_lock = threading.Lock()
        self._rehearsal = None
        self._station_game = None
        self.station_audio = StationAudio(cfg)
        self.station_skill = StationSkill(self)
        self.preparation = Preparation(cfg.root)
        self.passkeys = None
        if cfg.passkey_origin:
            from .passkeys import Passkeys
            self.passkeys = Passkeys(cfg.runtime / 'passkeys.json', cfg.passkey_origin, cfg.admin_password)

    @property
    def rehearsal(self):
        with self.rehearsal_lock:
            if self._rehearsal is None:
                self._rehearsal = Rehearsal(self.cfg, self.runner_override)
            return self._rehearsal

    @property
    def station_game(self):
        with self.rehearsal_lock:
            if self._station_game is None:
                self._station_game = Rehearsal(self.cfg, self.runner_override, storage_name="station-game")
            return self._station_game

    def station_clip(self, url):
        if not isinstance(url, str):
            raise ValueError("Не выбрана реплика.")
        speech = re.fullmatch(r"/api/rehearsal/speech/([a-zA-Z0-9_]+)", url)
        if speech:
            path = self.station_game.speech_path(speech[1])
        else:
            match = re.fullmatch(r"/api/audio/([a-zA-Z0-9_]+)", url)
            clip = self.content.clips.get(match[1]) if match else None
            if not clip or clip["id"] in OBSOLETE_AUDIO or (clip["id"] == "A04" and clip["text"] != FIRST_CONTACT):
                raise ValueError("Запись недоступна.")
            path = clip["path"]
        if not path.is_file():
            raise ValueError("Файл записи недоступен.")
        return path

    def readiness(self):
        return {"audio": len(self.content.clips), "sounds": len([x for x in self.content.clips if x in self.content.sounds]),
                "skill": bool(self.cfg.skill_id), "public_url": bool(self.cfg.public_url),
                "station": self.transport.configured, "station_stop": bool(self.cfg.stop_scenario_id),
                "launch_scenario": bool(self.cfg.scenario_id), "scenario_access": bool(self.cfg.yandex_token),
                "codex": self.cfg.codex_enabled and Path(self.cfg.codex_path).is_file(),
                "voice_access": bool(self.cfg.skill_id and self.cfg.public_url),
                "webhook_path": "/alice/" + self.cfg.webhook_secret}

    def state(self):
        return {"game": self.store.get(), "catalog": self.content.public(), "readiness": self.readiness()}

    def _send(self, pending_id, stop=False, epoch=None):
        with self.transport_lock:
            g = self.store.get()
            if stop:
                if g["epoch"] != epoch or g["phase"] != "paused":
                    return
            elif not g["pending"] or g["pending"]["id"] != pending_id:
                return
            try:
                self.transport.launch(stop=stop)
                self.store.delivery_status(pending_id, "sent")
            except Exception:
                self.store.delivery_status(pending_id, "failed")

    def action(self, body):
        action, key = body.get("action"), body.get("key")
        if not isinstance(key, str) or not key:
            raise ValueError("У команды отсутствует ключ")
        clip_id = body.get("clip")
        if action in {"start", "repeat", "play"}:
            if action == "start":
                clip_id = "A01"
            elif action == "repeat":
                clip_id = self.store.get().get("last_clip")
            clip = self.content.clips.get(clip_id)
            if not clip:
                raise ValueError("Запись не выбрана")
            mode = body.get("mode", "station")
            if mode != "station":
                raise ValueError("Игровые записи запускаются только на колонке.")
            if not self.transport.configured or not self.cfg.skill_id:
                raise ValueError("Сначала подключите Алису и запуск колонки в разделе «Подключение».")
            self.content.tts(clip_id)
            g = self.store.act(action, key, clip=clip, chapter=clip["chapter"])
            pending = g["pending"]
            if mode == "station" and pending and pending["status"] == "queued":
                with self.state_lock:
                    current = self.store.get().get("pending")
                    if current and current["id"] == pending["id"] and current["status"] == "queued":
                        self.store.delivery_status(pending["id"], "sending")
                        threading.Thread(target=self._send, args=(pending["id"],), daemon=True).start()
            return self.store.get()
        if action in {"pause", "stop", "resume"}:
            with self.state_lock:
                created = not self.store.action_seen(key)
                g = self.store.act(action, key)
                if created and action in {"pause", "stop"} and self.cfg.stop_scenario_id and self.transport.configured:
                    threading.Thread(target=self._send, args=("", True, g["epoch"]), daemon=True).start()
            return g
        if action == "evidence":
            if body.get("evidence") not in {e["id"] for e in self.content.case["evidence"]}:
                raise ValueError("Неизвестная улика")
            return self.store.act(action, key, evidence=body["evidence"], found=body.get("found", True) is True)
        if action == "hint":
            if body.get("task") not in {h["id"] for h in self.content.case["hints"]}:
                raise ValueError("Неизвестная задача")
            return self.store.act(action, key, evidence=body["task"], chapter=int(body["level"]))
        raise ValueError("Неизвестное действие")

    def save_settings(self, body):
        if self.cfg.cloud_mode:
            raise ValueError('Настройки облачного сервера задаются при развёртывании.')
        fields = {"skill_id", "alice_user", "alice_application", "public_url", "scenario_id", "stop_scenario_id", "yandex_token", "codex_enabled"}
        settings_path = self.cfg.runtime / "config.json"
        settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
        for key in fields:
            if key not in body:
                continue
            value = body[key]
            if key == "codex_enabled":
                if not isinstance(value, bool):
                    raise ValueError("Неверная настройка Codex")
            elif not isinstance(value, str) or len(value) > 4096:
                raise ValueError("Неверная настройка")
            if key == "public_url" and value and not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::\d+)?/?", value):
                raise ValueError("Нужен HTTPS-адрес без пути")
            # Empty password fields mean 'keep stored token', never echo secrets.
            if key == "yandex_token" and not value:
                continue
            settings[key] = value
        if "sounds" in body:
            sounds = body["sounds"]
            if not isinstance(sounds, dict) or not set(sounds) <= self.content.clips.keys():
                raise ValueError("Неверный список звуков")
            for value in sounds.values():
                if not isinstance(value, str) or not re.fullmatch(r"dialogs-upload/[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+\.opus", value):
                    raise ValueError("Неверная ссылка на звук")
            (self.cfg.runtime / "sounds.json").write_text(json.dumps(sounds, ensure_ascii=False, indent=2))
            (self.cfg.runtime / "sounds.json").chmod(0o600)
            self.content.sounds = sounds
        settings_path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
        settings_path.chmod(0o600)
        for key in fields:
            if key in settings:
                setattr(self.cfg, key, settings[key])
        return self.readiness()


class Handler(BaseHTTPRequestHandler):
    server_version = "SofiQuest"

    @property
    def app(self):
        return self.server.app

    def log_message(self, fmt, *args):
        # Request lines can contain the private webhook path. Do not log them.
        pass

    def _headers(self, status, kind="application/json; charset=utf-8", size=None, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        if size is not None:
            self.send_header("Content-Length", str(size))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()

    def _json(self, value, status=200, extra=None):
        raw = json.dumps(value, ensure_ascii=False).encode()
        self._headers(status, size=len(raw), extra=extra)
        self.wfile.write(raw)

    def _new_session(self):
        token = secrets.token_urlsafe(32)
        self.app.sessions[token] = time.time()+43200
        public_host = urlsplit(self.app.cfg.public_url).netloc
        passkey_host = urlsplit(self.app.cfg.passkey_origin).netloc
        secure = "; Secure" if self.headers.get("Host") in {public_host, passkey_host} - {""} else ""
        return self._json({"ok": True}, extra={"Set-Cookie": f"quest_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200{secure}"})

    def _authorized(self):
        if self._local_access():
            return True
        bearer = self.headers.get("Authorization", "")
        if bearer.startswith("Bearer ") and hmac.compare_digest(bearer[7:], self.app.cfg.admin_password):
            return True
        try:
            cookie = cookies.SimpleCookie(self.headers.get("Cookie", ""))
            token = cookie.get("quest_session")
            return bool(token and self.app.sessions.get(token.value, 0) > time.time())
        except cookies.CookieError:
            return False

    def _local_access(self):
        try:
            host = urlsplit('http://' + self.headers.get('Host', '')).hostname
        except ValueError:
            return False
        return self.app.cfg.local_access and self.client_address[0] in {'127.0.0.1', '::1'} and host in {'127.0.0.1', 'localhost', '::1'}

    def _same_origin(self):
        origin = self.headers.get("Origin")
        if not origin:
            return True  # CLI clients still require authentication and JSON.
        allowed = {self.headers.get("Host"), urlsplit(self.app.cfg.public_url).netloc}
        return urlsplit(origin).netloc in allowed

    def _body(self):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Ожидается JSON")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 65536:
            raise ValueError("Недопустимый размер запроса")
        value = json.loads(self.rfile.read(size))
        if not isinstance(value, dict):
            raise ValueError("Ожидается объект")
        return value

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            return self._json({"ok": True})
        if path == '/api/passkeys/available':
            return self._json({'enabled': bool(self.app.passkeys),
                               'registered': bool(self.app.passkeys and self.app.passkeys.has_credentials())})
        if path.startswith("/api/"):
            if not self._authorized():
                return self._json({"error": "Нужен вход в пульт"}, 401)
            if path == "/api/state":
                return self._json({**self.app.state(), 'local_access': self._local_access()})
            if path == '/api/preparation':
                return self._json(self.app.preparation.data())
            for prefix, resolver, kind in [
                ('/api/preparation/handout/',self.app.preparation.image_path,'image/webp'),
                ('/api/preparation/artifact/',self.app.preparation.artifact_path,'image/webp'),
                ('/api/preparation/pdf/',self.app.preparation.pdf_path,'application/pdf')]:
                if path.startswith(prefix):
                    try:
                        source = resolver(unquote(path.removeprefix(prefix)))
                    except ValueError:
                        return self._json({'error':'Материал подготовки не найден'},404)
                    if not source.is_file():
                        return self._json({'error':'Файл подготовки не найден'},404)
                    raw = source.read_bytes()
                    self._headers(200,kind,len(raw))
                    self.wfile.write(raw)
                    return
            if path == "/api/skill/readiness":
                skill = self.app.station_skill
                if self.app.cfg.cloud_mode:
                    return self._json(skill.readiness())
                return self._json({"connected": time.time() - skill.relay_online < 45,
                                   "last_request": skill.last_request, "station_seen_at": skill.station_seen_at})
            if path.startswith("/api/skill/status/"):
                return self._json(self.app.station_skill.status(path.rsplit("/", 1)[1]))
            if path == "/api/bluetooth/outputs":
                try:
                    return self._json(self.app.station_audio.outputs())
                except Exception:
                    return self._json({"error": "Не удалось получить список аудиоустройств Mac."}, 503)
            if path.startswith("/api/bluetooth/status/"):
                return self._json(self.app.station_audio.status(path.rsplit("/", 1)[1]))
            if path == "/api/station/state":
                return self._json(self.app.station_game.state())
            if path == "/api/rehearsal/state":
                return self._json(self.app.rehearsal.state())
            if path.startswith('/api/rehearsal/speech/'):
                try:
                    game = self.app.station_game if self.app.cfg.cloud_mode else self.app.rehearsal
                    source = game.speech_path(unquote(path.removeprefix('/api/rehearsal/speech/')))
                except ValueError:
                    return self._json({'error': 'Реплика не найдена'}, 404)
                if not source.is_file():
                    return self._json({'error': 'Локальная реплика пока не подготовлена'}, 404)
                raw = source.read_bytes()
                self._headers(200, 'audio/mpeg', len(raw))
                self.wfile.write(raw)
                return
            if path.startswith(("/api/rehearsal/handout/", "/api/station/handout/")):
                try:
                    game = self.app.station_game if path.startswith('/api/station/') else self.app.rehearsal
                    source = game.document_path(unquote(path.rsplit('/', 1)[1]))
                except ValueError:
                    return self._json({'error': 'Документ ещё не получен или не существует'}, 404)
                if not source.is_file():
                    return self._json({'error': 'Изображение документа пока не подготовлено'}, 404)
                raw = source.read_bytes()
                self._headers(200, 'image/webp', len(raw))
                self.wfile.write(raw)
                return
            if path == "/api/settings":
                fields = ["skill_id", "alice_user", "alice_application", "public_url", "scenario_id", "stop_scenario_id", "codex_enabled"]
                value = {k: getattr(self.app.cfg, k) for k in fields}
                value["webhook_url"] = self.app.cfg.public_url.rstrip("/") + "/alice/" + self.app.cfg.webhook_secret
                value["sounds"] = self.app.content.sounds
                return self._json(value)
            if path.startswith("/api/audio/"):
                clip = self.app.content.clips.get(unquote(path.removeprefix("/api/audio/")))
                if clip and clip['id'] in OBSOLETE_AUDIO:
                    return self._json({'error':'Эта запись заменена; новая реплика пока доступна текстом.'},404)
                if not clip:
                    return self._json({"error": "Запись не найдена"}, 404)
                if clip['id']=='A04' and clip['text']!=FIRST_CONTACT:
                    return self._json({'error':'Новая запись информатора ещё не подключена; согласованный текст доступен в сцене.'},404)
                raw = clip["path"].read_bytes()
                start, end, status = 0, len(raw)-1, 200
                range_header = self.headers.get("Range", "")
                if range_header:
                    m = re.fullmatch(r"bytes=(\d+)-(\d*)", range_header)
                    if not m:
                        return self._json({"error": "Неверный диапазон"}, 416)
                    start = int(m[1]); end = min(int(m[2]) if m[2] else end, end)
                    if start > end:
                        return self._json({"error": "Неверный диапазон"}, 416)
                    status = 206
                extra = {"Accept-Ranges": "bytes"}
                if status == 206:
                    extra["Content-Range"] = f"bytes {start}-{end}/{len(raw)}"
                self._headers(status, "audio/mpeg", end-start+1, extra)
                self.wfile.write(raw[start:end+1]); return
            return self._json({"error": "Не найдено"}, 404)
        files = {"/": "index.html", "/station": "index.html", "/station.js": "station.js", "/preparation":"preparation.html", "/preparation.js":"preparation.js", "/preparation.css":"preparation.css", "/app.js": "app.js", "/rehearsal.js": "rehearsal.js", "/scene-player.js": "scene-player.js", "/rehearsal-deliveries.js": "rehearsal-deliveries.js", "/style.css": "style.css", "/manifest.webmanifest": "manifest.webmanifest", "/icon-192.png":"icon-192.png", "/icon-512.png":"icon-512.png", "/service-worker.js":"service-worker.js"}
        if path not in files:
            return self._json({"error": "Не найдено"}, 404)
        source = self.app.cfg.root / "app/static" / files[path]
        raw = source.read_bytes()
        self._headers(200, mimetypes.guess_type(source)[0] or "text/plain", len(raw))
        self.wfile.write(raw)

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            body = self._body()
            if path.startswith("/alice/"):
                if not hmac.compare_digest(path.removeprefix("/alice/"), self.app.cfg.webhook_secret):
                    return self._json({"error": "Не найдено"}, 404)
                if self.app.cfg.cloud_mode or self.app.station_skill.relay_file.is_file():
                    return self._json(self.app.station_skill.handle(body))
                return self._json(self.app.dialog.handle(body))
            if not self._same_origin():
                return self._json({"error": "Запрос с другого сайта отклонён"}, 403)
            if path in ('/api/passkeys/auth/options', '/api/passkeys/auth/finish'):
                if not self.app.passkeys:
                    return self._json({'error': 'Вход по отпечатку ещё не настроен.'}, 404)
                if path.endswith('/options'):
                    key = self.client_address[0]
                    with self.app.auth_lock:
                        attempts = [t for t in self.app.rate.get(key, []) if t > time.time()-60]
                        if len(attempts) >= 8:
                            return self._json({'error': 'Подождите минуту перед следующей попыткой.'}, 429)
                        attempts.append(time.time())
                        self.app.rate[key] = attempts
                    return self._json(self.app.passkeys.authentication_options())
                self.app.passkeys.finish_authentication(body.get('token', ''), body.get('credential', {}))
                return self._new_session()
            if path == "/api/login":
                key = self.client_address[0]
                with self.app.auth_lock:
                    attempts = [t for t in self.app.rate.get(key, []) if t > time.time()-60]
                    if len(attempts) >= 8:
                        return self._json({"error": "Подождите минуту перед следующей попыткой"}, 429)
                    attempts.append(time.time()); self.app.rate[key] = attempts
                if not hmac.compare_digest(str(body.get("password", "")), self.app.cfg.admin_password):
                    return self._json({"error": "Неверный ключ пульта"}, 401)
                return self._new_session()
            if not self._authorized():
                return self._json({"error": "Нужен вход в пульт"}, 401)
            if path in ('/api/passkeys/register/options', '/api/passkeys/register/finish'):
                if not self.app.passkeys:
                    return self._json({'error': 'Вход по отпечатку ещё не настроен.'}, 404)
                if path.endswith('/options'):
                    return self._json(self.app.passkeys.registration_options())
                self.app.passkeys.finish_registration(body.get('token', ''), body.get('credential', {}))
                return self._json({'ok': True})
            if path == "/api/logout":
                cookie = cookies.SimpleCookie(self.headers.get("Cookie", ""))
                token = cookie.get("quest_session")
                if token:
                    self.app.sessions.pop(token.value, None)
                return self._json({"ok": True}, extra={"Set-Cookie": "quest_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"})
            if path == "/api/action":
                return self._json({"game": self.app.action(body)})
            if path == "/api/skill/check":
                return self._json(self.app.station_skill.check_connection())
            if path == "/api/skill/queue":
                return self._json(self.app.station_skill.queue_from_panel(body))
            if path == "/api/skill/stop":
                return self._json(self.app.station_skill.stop(body["id"]))
            if path == "/api/bluetooth/select":
                return self._json(self.app.station_audio.outputs(select=body["uid"]))
            if path == "/api/bluetooth/play":
                return self._json(self.app.station_audio.play(body["id"], self.app.station_clip(body["url"])))
            if path == "/api/bluetooth/stop":
                return self._json(self.app.station_audio.stop(body["id"]))
            if path.startswith(("/api/rehearsal/", "/api/station/")):
                game = self.app.station_game if path.startswith("/api/station/") else self.app.rehearsal
                operation = path.split("/", 3)[-1]
                if operation == "action":
                    if path.startswith('/api/station/') and body.get('action') in ('navigate', 'event', 'listen'):
                        self.app.station_skill.require_connection()
                    return self._json(game.action(body))
                if operation == "ask":
                    return self._json(game.ask(body.get("text")))
                if operation == "poll":
                    return self._json(game.poll(body.get("job_id")))
            if path == "/api/settings":
                return self._json(self.app.save_settings(body))
            if path == "/api/ask":
                question = body.get("text", "")
                if not isinstance(question, str) or not question.strip():
                    raise ValueError("Введите вопрос")
                with self.app.dialog.delivery_lock:
                    result = self.app.dialog._handle({"request": {"type": "SimpleUtterance", "original_utterance": question}}, "panel:"+secrets.token_hex(12), time.monotonic())
                return self._json(result)
            return self._json({"error": "Не найдено"}, 404)
        except Conflict as e:
            self._json({"error": str(e)}, 409)
        except (ValueError, TypeError, KeyError) as e:
            self._json({"error": str(e)[:300]}, 400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self._json({"error": "Не удалось выполнить действие. Прогресс игры сохранён."}, 500)


def make_server(cfg, runner=None, transport=None):
    if not cfg.cloud_mode and cfg.host not in {"127.0.0.1", "localhost"}:
        raise ValueError("Пульт ведущей доступен только на Mac по адресу 127.0.0.1.")
    if cfg.cloud_mode and cfg.host != '0.0.0.0':
        raise ValueError('Облачный сервер должен слушать 0.0.0.0.')
    server = ThreadingHTTPServer((cfg.host, cfg.port), Handler)
    server.daemon_threads = True
    server.app = Application(cfg, runner, transport)
    return server


def make_phone_server(application, host, port):
    """Expose the existing app on one private IPv4 interface, with normal authentication."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("Для телефона нужен локальный IPv4-адрес Mac.") from exc
    private_networks = tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))
    if address.version != 4 or not any(address in network for network in private_networks):
        raise ValueError("Для телефона нужен частный IPv4-адрес сети Wi-Fi.")
    server = ThreadingHTTPServer((str(address), port), Handler)
    server.daemon_threads = True
    server.app = application
    return server


class AliceHandler(Handler):
    """Public listener: no admin API, panel, audio files or login route."""
    def _body(self):
        try:
            return super()._body()
        except ValueError as e:
            status = {"time": time.time(), "error": str(e)[:200],
                      "content_type": self.headers.get("Content-Type"),
                      "content_length": self.headers.get("Content-Length"),
                      "transfer_encoding": self.headers.get("Transfer-Encoding")}
            path = self.app.cfg.runtime / "webhook_diagnostic.json"
            path.write_text(json.dumps(status, ensure_ascii=False))
            path.chmod(0o600)
            raise

    def do_GET(self):
        if urlsplit(self.path).path == "/healthz":
            return self._json({"ok": True, "service": "alice-webhook"})
        return self._json({"error": "Не найдено"}, 404)

    def do_POST(self):
        path = urlsplit(self.path).path
        if not hmac.compare_digest(path, "/alice/" + self.app.cfg.webhook_secret):
            return self._json({"error": "Не найдено"}, 404)
        return super().do_POST()


def make_alice_server(application, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), AliceHandler)
    server.daemon_threads = True
    server.app = application
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--phone-host", default="")
    parser.add_argument("--alice-port", type=int, default=8789)
    args = parser.parse_args()
    cfg = Config.load()
    if args.host:
        cfg.host = args.host
    if args.port is not None:
        cfg.port = args.port
    server = make_server(cfg)
    if cfg.cloud_mode:
        print('Облачный игровой сервер запущен; сохранения в Turso.', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return
    phone_server = None
    if args.phone_host:
        try:
            phone_server = make_phone_server(server.app, args.phone_host, server.server_port)
            threading.Thread(target=phone_server.serve_forever, daemon=True).start()
            print(f"Пульт на телефоне: http://{args.phone_host}:{server.server_port}/station", flush=True)
        except (ValueError, OSError) as exc:
            print(f"Пульт на телефоне недоступен: {exc}", flush=True)
    server.app.station_skill.connect_render()
    public_server = make_alice_server(server.app, args.alice_port)
    threading.Thread(target=public_server.serve_forever, daemon=True).start()
    print(f"Пульт квеста: http://{cfg.host}:{server.server_port}", flush=True)
    print('На этом Mac приложение открывается без ключа.' if cfg.local_access else f"Ключ входа сохранён в {cfg.runtime / 'config.json'}; секреты в журнал не выводятся.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if phone_server:
            phone_server.shutdown()
            phone_server.server_close()
        public_server.shutdown()
        public_server.server_close()
        server.server_close()


if __name__ == "__main__":
    main()
