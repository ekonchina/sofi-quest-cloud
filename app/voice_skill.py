"""The Mac queues a scene. A real Alice request consumes it and keeps the microphone open."""
from collections import deque
import json
import re
import threading
import time
from urllib.request import Request, urlopen

from .content import normalize
from . import parcel_hints
from .packages import HINT_PACKETS
from .dialog import answer
from .friends_gifts import OBSOLETE_AUDIO
from .scenes import SPEECH, LATE_SCENE_RECORDINGS, final_letter
from .document_answers import IDENTITY_REPLY, PRESENTED_RIGHTS_REPLY, TICKET_REPLY, RECIPIENT_REPLY, PACKAGE_REPLY, document_answer

DOCUMENT_RECORDINGS = {
    IDENTITY_REPLY: 'answer_identity',
    PRESENTED_RIGHTS_REPLY: 'answer_pass_rights',
    TICKET_REPLY: 'answer_ticket',
    RECIPIENT_REPLY: 'answer_recipient',
    PACKAGE_REPLY: 'answer_package',
    document_answer('Информатор, что известно о торговцах Призрачного города?', ['rules', 'stub', 'message1'])['text']: 'answer_traders',
    document_answer('что подтверждает жалоба', ['complaint'])['text']: 'complaint_facts',
    document_answer('как жалоба связана с рекламой', ['complaint', 'tag'])['text']: 'complaint_ad',
    document_answer('свиток из жалобы это свиток Софи', ['complaint', 'passport'])['text']: 'complaint_link',
    document_answer('свиток из жалобы это свиток Софи', ['complaint', 'passport', 'ledger'])['text']: 'complaint_link_after_trade',
    document_answer('кто такой Фэн', ['complaint'])['text']: 'complaint_feng',
    document_answer('Информатор, можно опросить Фэна?', ['complaint'])['text']: 'feng_interview',
    document_answer('Информатор, можно опросить Фэна?', ['complaint', 'ledger'])['text']: 'feng_after_trade',
    document_answer('кто такой Фэн', ['complaint', 'identification'])['text']: 'complaint_feng_identified',
    document_answer('что показывает торговая книга', ['complaint', 'ledger'])['text']: 'complaint_findings',
    document_answer('как запросить торговые документы', ['complaint'])['text']: 'complaint_trade_route',
    document_answer('как запросить торговые документы', ['complaint', 'ledger', 'preorder'])['text']: 'informant_trade_repeat',
}


def response_pages(parts):
    pages = []
    start = 0
    while start < len(parts):
        end = start
        text_size = tts_size = 0
        last_spoken_boundary = start
        while end < len(parts):
            shown, _, size = parts[end]
            text_size += len(shown) + int(bool(text_size and shown))
            tts_size += size + int(end > start)
            if end > start and (text_size > 1000 or tts_size > 1024):
                break
            end += 1
            # Keep a scripted silence with the words on both sides of it.
            if end == len(parts) or (shown and parts[end][0]):
                last_spoken_boundary = end
        end = last_spoken_boundary if last_spoken_boundary > start else end
        page = parts[start:end]
        text = ' '.join(shown for shown, _, _ in page if shown)
        tts = ' '.join(spoken for _, spoken, _ in page)
        pages.append(answer(text or 'Продолжаем.', tts=tts))
        start = end
    return pages


def playback_seconds(tts, recordings):
    # The skill protocol acknowledges delivery, but does not report the end of native TTS.
    for tag, seconds in recordings.items():
        tts = tts.replace(tag, f' sil <[{round(seconds * 1000)}]> ')
    pauses = re.findall(r'sil <\[(\d+)\]>', tts)
    words = re.sub(r'sil <\[\d+\]>', ' ', tts).split()
    return len(words) / 2.1 + sum(int(ms) for ms in pauses) / 1000 + 2


def asks_for_blessing_record(command):
    words = command.split()
    request = ('прошу', 'предостав', 'выда', 'переда', 'дай', 'пришли', 'пришлите', 'запроси', 'запрашива', 'нужн', 'получить')
    return (any(word.startswith(request) for word in words)
            and any(word.startswith(('запис', 'выписк', 'сведени')) for word in words)
            and any(word.startswith(('благослов', 'свитк', 'свиток')) for word in words))


class StationSkill:
    def __init__(self, app):
        self.app = app
        self.lock = threading.RLock()
        self.current = None
        self.parts = deque()
        self.continuation_delays = deque()
        self.continuation_timer = None
        self.activation_deadline = None
        self.activation_error = None
        self.followup = deque()
        self.last_request = 0
        self.relay_online = 0
        self.station_seen_at = 0
        self.check_deadline = 0
        self.ready_until = 0
        self.check_error = ''
        self.relay_file = app.cfg.runtime / 'render-voice.json'

    def readiness(self):
        with self.lock:
            now = time.monotonic()
            if self.check_deadline and now >= self.check_deadline:
                self.check_deadline = 0
                self.check_error = 'Станция не ответила. Проверьте питание и Wi-Fi колонки. Скажите: «Алиса, запусти навык Небесная канцелярия». В Доме с Алисой проверьте, что сценарий «Квест Софи» вызывает этот навык на нужной колонке. В Яндекс Диалогах проверьте адрес обработчика навыка. Затем повторите проверку.'
            configured = bool(self.app.cfg.skill_id and self.app.cfg.yandex_token)
            return {'connected': now < self.ready_until, 'checking': bool(self.check_deadline),
                    'can_call_opening': configured and not self.check_deadline,
                    'message': self.check_error, 'last_request': self.last_request,
                    'station_seen_at': self.station_seen_at}

    def check_connection(self):
        with self.lock:
            status = self.readiness()
            if status['checking'] or status['connected']:
                return status
            self._expire_activation()
            if self.parts:
                raise ValueError('Дождитесь передачи текущей реплики.')
            if not self.app.cfg.skill_id or not self.app.cfg.yandex_token:
                self.check_error = 'Для пульта нужно настроить ID навыка «Небесная канцелярия» и доступ к запуску сценариев Дома с Алисой.'
                return self.readiness()
            self.check_error = ''
            self.check_deadline = time.monotonic() + 30
            deadline = self.check_deadline
        try:
            self.app.transport.launch_quest()
        except (ValueError, OSError) as exc:
            with self.lock:
                if self.check_deadline == deadline:
                    self.check_deadline = 0
                    self.check_error = str(exc) + ' Проверьте сценарий «Квест Софи» в Доме с Алисой и повторите проверку.'
        return self.readiness()

    def require_connection(self):
        if self.app.cfg.cloud_mode and not self.readiness()['connected']:
            raise ValueError('Сначала проверьте связь с Алисой на пульте.')

    def queue_from_panel(self, body):
        keys = body['keys']
        launch = body.get('auto_launch') is True
        if isinstance(keys, list):
            if 'alice_final_letter' in keys and 'message10' not in self.app.station_game.state()['progress']['opened']:
                raise ValueError('Сначала найдите и откройте конверт с письмом Се Ляня.')
            for document in HINT_PACKETS:
                if 'alice_parcel_' + document in keys and not parcel_hints.available(document, self.app.station_game.state()['progress']):
                    raise ValueError('Сначала получите след, который ведёт к этому конверту.')
        if self.app.cfg.cloud_mode and not self.readiness()['connected']:
            # A single call can both reach the Station and deliver the first words.
            # No progress is recorded by queueing them. Only the Station can claim them.
            if not (launch and keys == ['alice_intro', 'herald_opening'] and self.readiness()['can_call_opening']):
                self.require_connection()
            progress = self.app.station_game.state()['progress']
            if progress['step'] != 'arrival' or 'kits' in progress['done']:
                self.require_connection()
        return self.queue(body['id'], keys, launch)

    def pieces(self, key):
        if key == 'alice_final_letter':
            text = final_letter(self.app.cfg.root)
            return [(text, text, len(text))]
        if key.startswith('alice_parcel_') and key.removeprefix('alice_parcel_') in HINT_PACKETS:
            text = HINT_PACKETS[key.removeprefix('alice_parcel_')]['alice_hint']
            return [(text, text, len(text))]
        if key.startswith('pause:') and key[6:] in ('8000', '3000'):
            duration = int(key[6:])
            tag = ' '.join(['sil <[4000]>'] * 2) if duration == 8000 else 'sil <[3000]>'
            return [('', tag, len(tag))]
        if key in SPEECH and key.startswith('alice_'):
            # Yandex speaks plain text in its own voice, even when a test MP3 exists.
            paragraphs = SPEECH[key]['text'].split('\n\n')
            units = []
            for paragraph in paragraphs:
                if (key in ('alice_help', 'alice_world') or len(paragraphs) > 1) and len(paragraph) <= 1000:
                    units.append(paragraph)
                else:
                    units.extend(re.split(r'(?<=[.!?])\s+', paragraph))
            return [(unit, unit, len(unit)) for unit in units]
        if key == 'H09_L3':
            text = self.app.content.tts(key)
            return [(text, text, len(text))]
        if key in OBSOLETE_AUDIO:
            raise ValueError('Для этой реплики готовится новая запись.')
        if key == 'informant_butterfly':
            links = json.loads((self.app.cfg.runtime / 'scene-sounds.json').read_text())
            resources = [links.get('informant_butterfly_1', ''), links.get('informant_butterfly_2', '')]
            if not all(re.fullmatch(r'dialogs-upload/[\w-]+/[\w.-]+\.opus', resource) for resource in resources):
                raise ValueError('Запись информатора ещё не подключена к навыку.')
            return [('Информатор.', f'<speaker audio="{resource}">', 0) for resource in resources]
        if key == 'xie_lian_blessing':
            raise ValueError('Поздравление читает ведущая.')
        if (key in SPEECH and SPEECH[key].get('recording_ready')) or key in DOCUMENT_RECORDINGS.values():
            source = self.app.cfg.runtime / 'scene-sounds.json'
            links = json.loads(source.read_text()) if source.is_file() else {}
            resource = links.get(key, '')
            title = SPEECH[key]['speaker'] if key in SPEECH else 'Ответ по документам'
            if not resource and (key in LATE_SCENE_RECORDINGS or key.startswith(('answer_', 'late_'))
                                 or key in ('informant_terrace_gift', 'informant_he_check')):
                if key not in SPEECH:
                    raise ValueError('Запись ответа ещё не подключена к навыку.')
                text = SPEECH[key]['text']
                return [(text, text, len(text))]
        elif key in self.app.content.clips:
            resource = self.app.content.sounds.get(key, '')
            title = self.app.content.clips[key]['role']
        else:
            raise ValueError('Эту реплику читает участница или ведущая.')
        if not re.fullmatch(r'dialogs-upload/[\w-]+/[\w.-]+\.opus', resource):
            raise ValueError('Запись персонажа ещё не подключена к навыку.')
        return [(title + '.', f'<speaker audio="{resource}">', 0)]

    def queue(self, identifier, keys, auto_launch=False):
        if not isinstance(identifier, str) or not re.fullmatch(r'[\w-]{12,80}', identifier):
            raise ValueError('Неверный номер команды.')
        if not isinstance(keys, list) or not 1 <= len(keys) <= 40 or not all(isinstance(k, str) for k in keys):
            raise ValueError('Не выбрана сцена.')
        parts = [(key, part) for key in keys for part in self.pieces(key)]
        pages = response_pages([part for _, part in parts])
        delays = deque()
        if auto_launch and len(pages) > 1:
            recordings = {}
            for key, (_, tag, _) in parts:
                if tag.startswith('<speaker audio=') and tag not in recordings:
                    if key in SPEECH:
                        manifest = self.app.cfg.root / 'app/assets/scene-speech/manifest.json'
                        seconds = json.loads(manifest.read_text())['speech'][key]['duration_seconds']
                    else:
                        seconds = self.app.content.clips[key]['duration']
                    recordings[tag] = seconds
            delays.extend(playback_seconds(page['response']['tts'], recordings) for page in pages[:-1])
        with self.lock:
            self._expire_activation()
            if self.current == identifier:
                return self.status(identifier)
            if self.parts:
                raise ValueError('Предыдущее сообщение ещё ожидает передачи.')
            self.current, self.parts = identifier, deque(pages)
            self.continuation_delays = delays
            self.activation_error = None
            self.activation_deadline = time.monotonic() + 30 if auto_launch else None
        if auto_launch:
            self._launch(identifier, len(pages))
        return self.status(identifier)

    def _launch(self, identifier, remaining):
        with self.lock:
            if self.current != identifier or len(self.parts) != remaining:
                return
            self.activation_deadline = time.monotonic() + 30
        # Yandex may deliver the new request before the scenario API returns.
        try:
            self.app.transport.launch_quest()
        except (ValueError, OSError) as exc:
            with self.lock:
                if self.current == identifier and len(self.parts) == remaining:
                    self._fail_activation(str(exc))

    def _cancel_timer(self):
        if self.continuation_timer is not None:
            self.continuation_timer.cancel()
            self.continuation_timer = None

    def _fail_activation(self, message):
        self._cancel_timer()
        self.continuation_delays.clear()
        self.parts.clear()
        self.activation_deadline = None
        self.activation_error = message
        self.ready_until = 0
        self.check_error = message

    def _expire_activation(self):
        if self.activation_deadline is not None and time.monotonic() >= self.activation_deadline:
            self._fail_activation('Станция не открыла навык за 30 секунд. Проверь команду в сценарии «Квест Софи».')

    def status(self, identifier):
        with self.lock:
            self._expire_activation()
            if self.current == identifier and self.activation_error:
                return {'status': 'failed', 'error': self.activation_error}
            return {'status': 'stopped' if self.current != identifier else ('queued' if self.parts else 'delivered')}

    def stop(self, identifier):
        with self.lock:
            if self.current == identifier:
                self._cancel_timer()
                self.continuation_delays.clear()
                self.current = None
                self.parts.clear()
                self.activation_deadline = None
                self.activation_error = None
            return self.status(identifier)

    def handle(self, payload):
        game = self.app.station_game
        response = game.dialog.handle(payload, respond=self._reply)
        self.last_request = time.time()
        return response

    def _reply(self, payload, key, started):
        request = payload.get('request', {})
        raw = str(request.get('command', request.get('original_utterance', '')) or '').strip()[:1200]
        cmd = normalize(raw)
        if cmd in {'выход', 'хватит', 'выйти', 'стоп', 'закрой навык', 'алиса хватит'}:
            with self.lock:
                self.stop(self.current)
            return answer('До связи.', end=True)
        if re.fullmatch(r'(?:алиса )?(?:(?:сделай|поставь|выстави|установи) )?громкость (?:на )?'
                        r'(?:\d{1,2}|ноль|один|два|три|четыре|пять|шесть|семь|восемь|девять|десять)', cmd):
            return answer('Выхожу из навыка. Теперь скажи Станции ещё раз: Алиса, ' + cmd.removeprefix('алиса ') + '.', end=True)
        # In an already open skill the Station sends the entire scenario command.
        get_next = cmd in {
            'передай сообщение', 'передать сообщение', 'передай послание', 'дальше',
            'продолжай', 'продолжить', 'начать игру', 'начни игру',
            'попроси небесную канцелярию передать сообщение',
            'алиса попроси небесную канцелярию передать сообщение',
        }
        with self.lock:
            self._expire_activation()
            # Only a request accepted by Dialog for this skill can acknowledge a check.
            meta = payload.get('meta', {})
            client = str(meta.get('client_id', '')).lower()
            interfaces = meta.get('interfaces')
            station = (any(tag in client for tag in ('station', 'yandexmini', 'quasar'))
                       or (isinstance(interfaces, dict) and 'screen' not in interfaces
                           and bool(payload.get('session', {}).get('application', {}).get('application_id'))))
            if station:
                self.station_seen_at = time.time()
                if self.check_deadline > time.monotonic() and (not cmd or get_next):
                    self.check_deadline = 0
                    self.check_error = ''
                    self.ready_until = time.monotonic() + 300
                    return answer('Небесная канцелярия на связи. Можете начать игру на телефоне.')
                if self.ready_until > time.monotonic():
                    self.ready_until = time.monotonic() + 300
            if getattr(self.app.cfg, 'cloud_mode', False) and self.parts and not station and (not cmd or get_next):
                return answer('Для этой сцены откройте навык на Станции.')
            if self.parts and (not cmd or get_next):
                if station:
                    self.ready_until = time.monotonic() + 300
                    self.check_error = ''
                self.activation_deadline = None
                self._cancel_timer()
                page = self.parts.popleft()
                if self.continuation_delays:
                    timer = threading.Timer(self.continuation_delays.popleft(), self._launch,
                                            args=(self.current, len(self.parts)))
                    timer.daemon = True
                    self.continuation_timer = timer
                    timer.start()
                return page
            if get_next and self.followup:
                return self.followup.popleft()
        if not cmd:
            return answer('Небесная канцелярия на связи. Что хотите узнать?')
        if get_next:
            return answer('Я на связи. Выберите сцену на пульте или задайте мне вопрос по делу.')
        game = self.app.station_game
        # Yandex may strip the skill invocation or include it in an already open session.
        if asks_for_blessing_record(cmd):
            with game.lock:
                progress = game.state()['progress']
                if progress['step'] == 'theft' and 'case' not in progress['done']:
                    if 'archive_request' in progress['done']:
                        return answer('Запрос уже принят. Найдите архивную посылку по подсказке дежурного.')
                    try:
                        parts = self.pieces('pause:3000') + self.pieces('chancellery_reply')
                    except (ValueError, OSError):
                        return answer('Запись дежурного сейчас недоступна. Обратитесь к ведущей.')
                    game.action({'action': 'event', 'event': 'archive_request'})
                    with self.lock:
                        self.followup.clear()
                    return response_pages(parts)[0]
        if cmd in {'ответ готов', 'готов ответ', 'повтори ответ'}:
            job = game.store.job()
            if not job:
                return game.dialog._job_reply()
            return {'version': '1.0', 'response': game.poll(job['id'])['response']}
        result = game.ask(raw)
        with self.lock:
            self.followup.clear()
        recording = DOCUMENT_RECORDINGS.get(result['response']['text']) if result.get('document_topic') else None
        if recording:
            try:
                return response_pages(self.pieces(recording))[0]
            except (ValueError, OSError):
                pass
        if not any(result.get(k) for k in ('sequence', 'speech', 'clip', 'todo')):
            return answer(result['response']['text'])
        sequence = result.get('sequence') or [result]
        parts = []
        for turn in sequence:
            audio = turn.get('speech') or turn.get('clip')
            if audio:
                try:
                    parts.extend(self.pieces(audio))
                    continue
                except (ValueError, FileNotFoundError):
                    pass
            text = turn.get('text') or turn.get('response', {}).get('text', '')
            if text:
                parts.append((text, text, len(text)))
        pages = response_pages(parts)
        if len(pages) > 1:
            with self.lock:
                self.followup = deque(pages[1:])
        return pages[0] if pages else answer('Я слушаю.')

    def connect_render(self):
        if not self.relay_file.is_file():
            return
        conf = json.loads(self.relay_file.read_text())
        url = conf['url'].rstrip('/')
        if not re.fullmatch(r'https://[a-z0-9-]+\.onrender\.com', url):
            return
        def post(route, data, timeout):
            req = Request(url + route, data=json.dumps(data).encode(), headers={
                'Authorization': 'Bearer ' + conf['token'], 'Content-Type': 'application/json'})
            with urlopen(req, timeout=timeout) as res:
                return json.load(res)
        def worker():
            while True:
                try:
                    self.relay_online = time.time() if post_health() else 0
                    item = post('/pull', {}, 25)
                    self.relay_online = time.time()
                    if item.get('id'):
                        reply = self.handle(item['payload'])
                        post('/reply', {'id':item['id'], 'answer':reply}, 5)
                except (OSError, ValueError, KeyError):
                    self.relay_online = 0
                    time.sleep(2)
        def post_health():
            with urlopen(url + '/healthz', timeout=10) as res:
                health = json.load(res)
                return health.get('ok') and health.get('mac_online')
        threading.Thread(target=worker, name='render-voice', daemon=True).start()
