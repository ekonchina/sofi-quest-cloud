"""Самостоятельный локальный прогон. Не вызывает транспорт Яндекса."""
import json
from pathlib import Path
import secrets
import threading
import time

from .brain import Brain
from .content import Content, normalize
from .dialog import Dialog, answer
from .rehearsal_data import CATALOG
from .printed_materials import CARD_IDS, PRINTED_FILES, printed_image
from .scenes import SPEECH, build_scenes
from .informant_note import FIRST_CONTACT
from .deliveries import inventory
from .store import Store
from .pei_dossier import PEI_INTRO, question_topic
from .discovery import SAMPLE_GUIDANCE, COMPARE_GUIDANCE, sample_question, sample_request
from .contacts import PEI_RECORDED_ONLY,SAMPLE_REPLY,pei_contact_intent,vague_document_question
from .study_questions import study_questions
from .late_investigation import OBSERVATION_REPLY, KEEPER_STATEMENT, event_blockers, inquiry_reply, late_answer, late_questions, repair_request_papers
from .request_availability import available_requests, request_available, repair_premature_requests
from . import parcel_hints
from .packages import HINT_PACKETS
from .contact_availability import CONTACTS, contact_known, available_contacts, named_later_contact
from .complaint_parcel import repair_legacy_parcel, trade_request
from .friends_gifts import migrate_friends_gifts, OBSOLETE_AUDIO, GIFT_ORIGIN, gift_requester_question

EVIDENCE = {'passport': 'passport', 'archive_pass': 'seal', 'false_pass': 'pass', 'stub': 'talon_archive',
            'receiver': 'talon_recipient', 'tag': 'butterfly', 'expertise': 'expertise', 'complaint': 'complaint',
            'preorder': 'preorder', 'intercept': 'intercept', 'workshop': 'workshop', 'ledger': 'ledger',
            'waybill': 'shipping', 'index': 'index', 'post': 'post', 'crossing': 'portals', 'agent': 'agent',
            'meeting': 'meeting', 'identification': 'identity', 'inventory': 'inventory', 'return_act': 'return'}


class Rehearsal:
    def __init__(self, cfg, runner=None, *, storage_name="rehearsal"):
        self.cfg = cfg
        self.station_mode = storage_name == 'station-game'
        self.catalog = CATALOG
        cfg.runtime.mkdir(parents=True, exist_ok=True)
        self.store = Store(cfg.runtime / f"{storage_name}.sqlite3")
        self.content = Content(cfg.root, cfg.runtime)
        self.brain = Brain(cfg, self.store, self.content, runner, context=cfg.runtime / f"{storage_name}-brain")
        self.dialog = Dialog(cfg, self.store, self.content, self.brain)
        self.lock = threading.RLock()
        self.steps = {s['id']: s for s in self.catalog['steps']}
        self.requests = {r['id']: r for r in self.catalog['requests']}
        with self.store.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS rehearsal (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)')
            db.execute('INSERT OR IGNORE INTO rehearsal VALUES (1, ?)', (json.dumps(self.initial()),))

    @staticmethod
    def initial():
        return {'script_revision': '6.3', 'split_observation_files':True, 'physical_evidence_revision':1, 'friends_gifts_revision':1, 'perfume_removed':True, 'jewel_removed':True, 'moon_envelope_revision':1, 'archive_parcel_revision': 1, 'document_timing_revision':1, 'discovery_revision':1, 'informant_message2_revision':1, 'request_access_revision':1, 'step': 'arrival', 'opened': [], 'early': [], 'done': [], 'results': {}, 'notes': [], 'chat': [], 'listened': [], 'receipts': [], 'optional_hints':[]}

    @staticmethod
    def _load(db):
        progress = json.loads(db.execute('SELECT value FROM rehearsal WHERE id=1').fetchone()[0])
        if progress.get('moon_envelope_revision') != 1:
            # Keep evidence already issued, but never grant the new envelope for finding the old key.
            opened_old_box = 'find7' in progress['done']
            for field in ('opened','early'):
                progress[field] = [k for k in progress.get(field, []) if k not in {'message6','message7'}]
            retired = {'message6','find6','find7'}
            progress['done'] = [k for k in progress['done'] if k not in retired]
            for k in retired:
                progress['results'].pop(k, None)
            if opened_old_box:
                progress['done'].append('open_moon_envelope')
                for k in ('intercept','waybill'):
                    if k not in progress['opened']:
                        progress['opened'].append(k)
            elif progress['step'] == 'find7':
                progress['step'] = 'find6'
            progress['moon_envelope_revision'] = 1
            Rehearsal._save(db, progress)
        if progress.get('step') == 'find5' or not progress.get('perfume_removed'):
            moved_to_pause = progress['step'] == 'find5'
            if moved_to_pause:
                progress['step'] = 'hot_tub'
            for field, removed in [('opened', {'message5', 'perfume_label'}),
                                   ('early', {'message5', 'perfume_label'}),
                                   ('done', {'message5', 'find5'}), ('listened', {'A16'})]:
                progress[field] = [key for key in progress.get(field, []) if key not in removed]
            for event in ('message5', 'find5'):
                progress.get('results', {}).pop(event, None)
            progress['receipts'] = [r for r in progress.get('receipts', [])
                                    if r.get('event') not in {'message5', 'find5'}]
            game = Store._game(db)
            pending_perfume = (game.get('pending') or {}).get('clip') == 'A16'
            if moved_to_pause:
                game['phase'] = 'active' if 'returned' in progress['done'] else 'paused'
                game['chapter'] = 5
                game['epoch'] += 1
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            if pending_perfume:
                game['pending'] = None
            if moved_to_pause or pending_perfume:
                game['revision'] += 1
                Store._save(db, game)
            progress['perfume_removed'] = True
            Rehearsal._save(db, progress)
        if not progress.get('jewel_removed'):
            for field in ('opened', 'early'):
                progress[field] = [key for key in progress.get(field, []) if key not in {'jewel_label', 'message9'}]
            progress['done'] = [key for key in progress.get('done', []) if key not in {'message9', 'find9'}]
            for key in ('message9', 'find9'):
                progress.get('results', {}).pop(key, None)
            progress['receipts'] = [r for r in progress.get('receipts', []) if r.get('event') not in {'message9', 'find9'}]
            progress['jewel_removed'] = True
            Rehearsal._save(db, progress)
        if progress.get('step') == 'find9':
            progress['step'] = 'reveal'
            game = Store._game(db)
            game['chapter'] = 7
            game['revision'] += 1
            if (game.get('pending') or {}).get('clip') == 'A22':
                game['pending'] = None
            Store._save(db, game)
            Rehearsal._save(db, progress)
        if progress.get('step') == 'morning':
            progress['step'] = 'blessing'
            game = Store._game(db)
            game['chapter'] = 8
            game['revision'] += 1
            Store._save(db, game)
            Rehearsal._save(db, progress)
        if progress.get('step') == 'interviews':
            progress['step'] = 'fraud'
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if progress.get('step') == 'compare_passes':
            progress['step'] = 'find1'
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if progress.get('step') == 'feast':
            progress['step'] = 'cooking'
            if 'cooking_done' not in progress['done']:
                progress['done'].append('cooking_done')
                progress.setdefault('results', {})['cooking_done'] = 'Все участницы готовы сесть за стол.'
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        progress.setdefault('receipts', [])
        progress.setdefault('optional_hints', [])
        if not progress.get('split_observation_files'):
            done = progress['done']
            if 'index' in done:
                if 'request_route' not in done:
                    done.insert(done.index('index'), 'request_route')
                progress['results']['index'] = OBSERVATION_REPLY
            if 'seal_observation_request' in done:
                done.remove('seal_observation_request')
                progress['results'].pop('seal_observation_request', None)
            if 'find8' in done and 'identification' in progress['opened']:
                for event_id in ('request_meeting','open_meeting_file'):
                    if event_id not in done:
                        done.append(event_id)
            progress['split_observation_files'] = True
            Rehearsal._save(db, progress)
        if migrate_friends_gifts(progress):
            game=Store._game(db)
            game.pop('rehearsal_context',None)
            game['epoch']+=1;game['revision']+=1
            if (game.get('pending') or {}).get('clip') in OBSOLETE_AUDIO:game['pending']=None
            db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            Store._save(db,game)
            db.execute('UPDATE rehearsal SET value=? WHERE id=1',(json.dumps(progress,ensure_ascii=False),))
        if repair_legacy_parcel(progress):
            db.execute('UPDATE rehearsal SET value=? WHERE id=1',(json.dumps(progress,ensure_ascii=False),))
        if progress.get('request_access_revision')!=1:
            invalid=repair_premature_requests(progress)
            if invalid:
                game=Store._game(db)
                game['found']=[key for key in game['found'] if key not in {EVIDENCE[d] for d in invalid if d in EVIDENCE}]
                game['epoch']+=1;game['revision']+=1
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
                Store._save(db,game)
            db.execute('UPDATE rehearsal SET value=? WHERE id=1',(json.dumps(progress,ensure_ascii=False),))
        if not progress.get('physical_evidence_revision'):
            withdrawn = repair_request_papers(progress)
            if withdrawn:
                game = Store._game(db)
                evidence = {EVIDENCE[d] for d in withdrawn if d in EVIDENCE}
                game['found'] = [d for d in game['found'] if d not in evidence]
                game.pop('rehearsal_context', None)
                game['epoch'] += 1
                game['revision'] += 1
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
                Store._save(db, game)
            progress['physical_evidence_revision'] = 1
            Rehearsal._save(db, progress)
        if progress.get('informant_message2_revision') != 1:
            # Withdraw only the empty next-message template previously bundled
            # with find1. Keep all real finds and a separately received message.
            if 'find1' in progress['done'] and 'message2' not in progress['done']:
                progress['opened'] = [d for d in progress['opened'] if d != 'message2']
                progress['early'] = [d for d in progress.get('early', []) if d != 'message2']
            progress['informant_message2_revision'] = 1
            db.execute('UPDATE rehearsal SET value=? WHERE id=1',(json.dumps(progress,ensure_ascii=False),))
        if progress.get('discovery_revision')!=1:
            if 'find1' in progress['done'] and 'seals' in progress['done'] and 'papers_studied' not in progress['done']:
                progress['done'].append('papers_studied')
                progress['results']['papers_studied']='Документы рассмотрены. Группа готова продолжить расследование.'
            progress['discovery_revision']=1
            db.execute('UPDATE rehearsal SET value=? WHERE id=1',(json.dumps(progress,ensure_ascii=False),))
        if progress.get('script_revision') != '6.3':
            # Keep existing finds, notes and chat when the opening kits change.
            if 'kits' in progress['done']:
                initial_documents = next(e['documents'] for s in CATALOG['steps'] if s['id'] == 'arrival'
                                         for e in s['actions'] if e['id'] == 'kits')
                for key in initial_documents:
                    if key not in progress['opened']:
                        progress['opened'].append(key)
            if 'case' in progress['done'] and 'blessing_record' not in progress['done']:
                progress['done'].insert(progress['done'].index('case'), 'blessing_record')
            for step in CATALOG['steps']:
                for event in step['actions']:
                    if event['id'] in progress['results']:
                        progress['results'][event['id']] = event['result']
            progress['script_revision'] = '6.3'
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if progress.get('archive_parcel_revision') != 1:
            # Previously issued papers remain issued. Old completion markers do not
            # force a second physical search, while an old request alone does not
            # count as opening the new parcel.
            if {'blessing_record', 'case', 'request:blessing'} & set(progress['done']):
                if 'archive_request' not in progress['done']:
                    position = progress['done'].index('case') if 'case' in progress['done'] else len(progress['done'])
                    progress['done'].insert(position, 'archive_request')
            if 'case' in progress['done']:
                if 'blessing_record' not in progress['done']:
                    progress['done'].insert(progress['done'].index('case'), 'blessing_record')
                case = next(e for s in CATALOG['steps'] if s['id'] == 'theft'
                            for e in s['actions'] if e['id'] == 'case')
                for key in case['documents']:
                    if key not in progress['opened']:
                        progress['opened'].append(key)
                progress['results']['case'] = case['result']
            progress['archive_parcel_revision'] = 1
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if progress.get('document_timing_revision') != 1:
            # Supplement completed finds; previously issued papers are never revoked.
            if 'kits' in progress['done'] and 'rules' not in progress['opened']:
                progress['opened'].append('rules')
            if 'archive_pass' in progress['opened'] and 'archive_sample' not in progress['done']:
                progress['done'].append('archive_sample')
            for step in CATALOG['steps']:
                for action in step['actions']:
                    if action['id'] in {'case','archive_sample'} and action['id'] in progress['done']:
                        progress['results'][action['id']] = action['result']
            progress['document_timing_revision'] = 1
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if 'find1' in progress['done'] and 'false_pass' in progress['opened'] and 'archive_pass' not in progress['opened']:
            # Ранее найденный конверт теперь содержит и официальный образец.
            progress['opened'].append('archive_pass')
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if 'kits' in progress['done'] and 'worksheet' not in progress['opened']:
            # Рабочий лист находится в уже открытом стартовом наборе Софи.
            progress['opened'].append('worksheet')
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if 'case' in progress['done']:
            # Update generated labels in old saves without changing finds or history.
            case = next(e for s in CATALOG['steps'] if s['id'] == 'theft'
                        for e in s['actions'] if e['id'] == 'case')
            labels = {'case':case['result']}
            if 'blessing_record' in progress['done']:
                labels['blessing_record'] = 'Справка о свитке и пропаже получена внутри посылки 2.1 вместе с журналом посещений архива.'
            if any(progress['results'].get(key) != text for key,text in labels.items()):
                progress['results'].update(labels)
                db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        if progress.get('step') == 'worlds':
            progress['step'] = 'theft' if 'dressed' in progress['done'] else 'arrival'
            game = Store._game(db)
            game['chapter'] = 2 if progress['step'] == 'theft' else 1
            game['epoch'] += 1
            game['revision'] += 1
            db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            Store._save(db, game)
            db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))
        return progress

    @staticmethod
    def _save(db, progress):
        db.execute('UPDATE rehearsal SET value=? WHERE id=1', (json.dumps(progress, ensure_ascii=False),))

    def _local_document_recording(self, text):
        from .voice_skill import DOCUMENT_RECORDINGS
        key=DOCUMENT_RECORDINGS.get(text)
        if not key:return None
        manifest=json.loads((self.cfg.root/'app/assets/scene-speech/manifest.json').read_text())['speech']
        item=manifest.get(key,{})
        path=self.cfg.root/'app/assets/scene-speech'/(key+'.mp3')
        if not item.get('recording_ready') or item.get('text')!=text or not path.is_file():return None
        return {'id':key,'speech':key,'kind':'speech','speaker':item.get('speaker','Информатор'),
                'title':item.get('speaker','Информатор'),'text':text,'url':'/api/rehearsal/speech/'+key,
                'recording_ready':True,'todo':False}

    def state(self):
        with self.lock, self.store.connect() as db:
            progress = self._load(db)
            game = self.store._game(db)
        pei_hint_allowed=('find_pei' in progress['optional_hints'] and 'incident' in progress['opened']
                          and self.steps[progress['step']]['chapter']>1)
        optional_ids=set()
        for event, document in parcel_hints.FIND_EVENTS.items():
            if ('request:' + document in progress['done'] and document not in progress['opened']
                    and parcel_hints.available(document, progress)):
                optional_ids.add(event)
        if pei_hint_allowed and 'pei' not in progress['opened']:optional_ids.add('find_pei')
        if self.steps[progress['step']]['chapter']>1:
            if {'archive_pass','false_pass'}<=set(progress['opened']) and 'seals' not in progress['done']:
                optional_ids.add('seals')
        if self.steps[progress['step']]['chapter']>1 and 'request:trade' in progress['done'] and not {'ledger','preorder'} <= set(progress['opened']):
            optional_ids.add('find_trade_documents')
        if self.steps[progress['step']]['chapter']>1 and 'request:workshop_register' in progress['done'] and 'workshop' not in progress['opened']:
            optional_ids.add('find_workshop_register')
        if self.steps[progress['step']]['chapter']>1 and 'request:he_check' in progress['done'] and 'he_receipt' not in progress['opened']:
            optional_ids.add('find_he_check')
        if self.steps[progress['step']]['chapter']>1 and 'find2' in progress['done'] and 'hua' not in progress['opened']:
            optional_ids.add('find_hua_dossier')
        optional=[a for a in self.catalog['optional_actions'] if a['id'] in optional_ids]
        chat_speech={}
        allowed_keys=[]
        if pei_hint_allowed:allowed_keys.append('alice_pei_dossier')
        if self.steps[progress['step']]['chapter']>1:
            if 'contact_pei' in progress['optional_hints']:allowed_keys.append('alice_pei_contact')
        for key in allowed_keys:chat_speech[key]=self._speech_turn(key)
        if self.steps[progress['step']]['chapter']>1 and 'request:trade' in progress['done']:
            for key in ['informant_trade_documents','informant_trade_hide','informant_trade_repeat']:
                chat_speech[key]=self._speech_turn(key)
        if 'request:workshop_register' in progress['done'] and self.steps[progress['step']]['chapter']>1:
            chat_speech['informant_workshop_full']=self._speech_turn('informant_workshop_full')
        if 'request:he_check' in progress['done'] and self.steps[progress['step']]['chapter']>1:
            chat_speech['informant_he_check']=self._speech_turn('informant_he_check')
        if progress['step']=='find7' and 'open_moon_envelope' in progress['done']:
            held=set(progress['opened'])
            if {'complaint','ledger','intercept'} <= held and 'identification' not in held:
                chat_speech['answer_informant_feng']=self._speech_turn('answer_informant_feng')
                if 'read_moon_documents' in progress['done']:
                    chat_speech['answer_informant_middleman']=self._speech_turn('answer_informant_middleman')
            if {'passport','stub','waybill'} <= held:
                chat_speech['answer_chancellery_package']=self._speech_turn('answer_chancellery_package')
        questions=study_questions(progress) or late_questions(progress)
        if not self.station_mode:
            for question in questions:
                key = 'late_' + question['id']
                if key in SPEECH:
                    question.update(status='recording', status_label='Ответ записан · ' + question['recipient'])
                    chat_speech[key] = self._speech_turn(key)
            for message in progress.get('chat', []):
                key = message.get('speech') or ''
                if key.startswith('late_') and key in SPEECH:
                    chat_speech[key] = self._speech_turn(key)
        if not self.station_mode and progress['step']=='fraud':
            from .document_answers import document_answer
            for question in questions:
                prepared=document_answer(question['question'],progress['opened'])
                recording=self._local_document_recording(prepared['text']) if prepared else None
                if question['id']=='trade_documents' and all(SPEECH[k].get('recording_ready') for k in ('informant_trade_documents','informant_trade_hide')):
                    question.update(status='recording',status_label='Ответ информатора записан')
                elif recording:
                    question.update(status='recording',status_label='Ответ информатора записан')
                    chat_speech[recording['id']]=recording
            for message in progress.get('chat',[]):
                recording=self._local_document_recording(message.get('text','')) if message.get('role')=='assistant' else None
                if recording:
                    message['speech']=recording['id'];message['todo']=False;chat_speech[recording['id']]=recording
        if self.station_mode:
            from .document_answers import document_answer
            from .voice_skill import DOCUMENT_RECORDINGS
            sounds_path=self.cfg.runtime / 'scene-sounds.json'
            sounds=json.loads(sounds_path.read_text()) if sounds_path.exists() else {}
            for message in progress.get('chat', []):
                if message.get('step') == 'fraud' and message.get('role') == 'assistant':
                    key = DOCUMENT_RECORDINGS.get(message.get('text'))
                    if key and key in sounds:
                        message['todo'] = False
            for question in questions:
                prepared=document_answer(question['question'],progress['opened'])
                key=DOCUMENT_RECORDINGS.get(prepared['text']) if prepared else None
                if question['id']=='trade_documents' and trade_request(question['question']):
                    key='informant_trade_documents'
                if key and key in sounds:
                    question['status']='recording'
                    question['status_label']='Ответ персонажа записан'
        return {'progress': progress, 'catalog': self.catalog, 'game': game, 'optional_actions':optional,
                'phone_audio': False,
                'available_contacts':available_contacts(progress),
                'study_questions':questions, 'event_blockers':event_blockers(progress),
                'available_requests':available_requests(self.catalog['requests'],progress),
                'chat_speech':chat_speech,
                'scenes': build_scenes(self.catalog, progress, self.content, station=self.station_mode),
                'inventory': inventory(progress),
                'codex': self.cfg.codex_enabled and Path(self.cfg.codex_path).is_file(),
                'clips': self.content.public()['clips']}

    def _open(self, progress, documents, early=False):
        for doc in documents:
            if doc not in progress['opened']:
                progress['opened'].append(doc)
                if early:
                    progress['early'].append(doc)

    def _receive_archive_sample(self, progress):
        if 'archive_pass' not in progress['opened']:
            raise ValueError('Сначала найдите и откройте конверт информатора с образцом.')
        documents = self.requests['archive_sample']['documents']
        fresh = [d for d in documents if d not in progress['opened']]
        self._open(progress, documents)
        if 'archive_sample' not in progress['done']:
            progress['done'].append('archive_sample')
        action = next(e for e in self.catalog['optional_actions'] if e['id'] == 'archive_sample')
        progress['results']['archive_sample'] = action['result']
        if not any(r.get('event')=='archive_sample' for r in progress['receipts']):
            progress['receipts'].append({'step':progress['step'],'event':'archive_sample','documents':documents,'new_documents':fresh})

    @staticmethod
    def _speech_turn(key):
        meta=SPEECH[key]
        return {'id':key,'speech':key,'kind':'speech' if meta['recording_ready'] else 'cue',**meta,
                'todo':not meta['recording_ready'],
                'title':meta['speaker'],'url':'/api/rehearsal/speech/'+key if meta['recording_ready'] else None}

    def _request_archive_sample(self, progress):
        if 'archive_pass' in progress['opened']:return []
        raise ValueError('Официальный образец находится в конверте информатора. Сначала найдите и откройте его.')

    def _request_workshop_register(self, progress):
        if self.steps[progress['step']]['chapter']==1 or not request_available(self.requests['workshop'],progress):
            raise ValueError('Сначала найдите рекламу с бабочкой и обратитесь к Хуа Чэну.')
        if 'workshop' in progress['opened']:
            return []
        if 'request:workshop_register' not in progress['done']:
            progress['done'].append('request:workshop_register')
            progress['receipts'].append({'step':progress['step'],'request':'workshop_register','documents':[],
                                         'new_documents':[],'place':'Запрос отправлен · реестр ещё не получен'})
        return [self._speech_turn('informant_workshop_full')]

    def _receive_workshop_register(self, progress):
        if 'request:workshop_register' not in progress['done'] or self.steps[progress['step']]['chapter']==1:
            raise ValueError('Сначала запросите реестр у информатора.')
        if 'find_workshop_register' not in progress['done']:
            fresh='workshop' not in progress['opened']
            self._open(progress,['workshop'],early=True)
            progress['done'].append('find_workshop_register')
            progress['results']['find_workshop_register']='Реестр получен. Сравните заказы с рекламой и бабочкой.'
            progress['receipts'].append({'event':'find_workshop_register','step':progress['step'],
                'documents':['workshop'],'new_documents':['workshop'] if fresh else [],'place':'За рыжим диваном'})

    def _request_trade_documents(self, progress):
        request=self.requests['trade']
        if self.steps[progress['step']]['chapter']==1 or not request_available(request,progress):
            raise ValueError('Сначала получите сведения о лавке, чтобы запросить её торговые документы.')
        fresh=[d for d in request['documents'] if d not in progress['opened']]
        if not fresh:
            return [self._speech_turn('informant_trade_repeat')]
        if 'request:trade' not in progress['done']:
            progress['done'].append('request:trade')
            progress['receipts'].append({'step':progress['step'],'request':'trade','documents':[],
                                         'new_documents':[],'place':'Запрос отправлен · конверт за картиной'})
        return [self._speech_turn('informant_trade_documents'), self._speech_turn('informant_trade_hide')]

    def _parcel_clue(self, document, progress):
        if not parcel_hints.available(document, progress):
            if document in parcel_hints.DOSSIERS:
                raise ValueError('Сначала получите документ, в котором появляется этот человек.')
            if document == 'check_qi':
                raise ValueError('Сначала выслушайте показания Ци Жуна.')
            if document == 'check_pei':
                raise ValueError('Сначала получите журнал архива.')
            raise ValueError('Сначала найдите бабочку и рекламу.')
        marker = 'request:' + document
        if document != 'hua' and marker not in progress['done']:
            progress['done'].append(marker)
        return parcel_hints.clue_turn(document, self.station_mode)

    def _request_he_check(self, progress):
        if progress['step'] == 'arrival' or not request_available(self.requests['check_he'], progress):
            raise ValueError('Сначала выслушайте Хэ Сюаня.')
        if 'he_receipt' in progress['opened']:return []
        if 'request:he_check' not in progress['done']:
            progress['done'].append('request:he_check')
            progress['receipts'].append({'step':progress['step'],'request':'he_check','documents':[],
                                         'new_documents':[],'place':'Запрос отправлен · конверт на холодильнике'})
        return [self._speech_turn('informant_he_check'),
                parcel_hints.clue_turn('check_he', self.station_mode)]

    def _receive_he_check(self, progress):
        if 'request:he_check' not in progress['done'] or self.steps[progress['step']]['chapter']==1:
            raise ValueError('Сначала попросите информатора проверить слова Хэ Сюаня.')
        if 'find_he_check' not in progress['done']:
            fresh=[key for key in ['check_he','he_receipt'] if key not in progress['opened']]
            self._open(progress,['check_he','he_receipt'],early=True)
            progress['done'].append('find_he_check')
            progress['results']['find_he_check']='Проверка получена: сравните запись о мастерской и времена счёта.'
            progress['receipts'].append({'event':'find_he_check','step':progress['step'],
                                         'documents':['check_he','he_receipt'],'new_documents':fresh,'place':'На холодильнике'})

    def _receive_trade_documents(self, progress):
        if 'request:trade' not in progress['done'] or self.steps[progress['step']]['chapter']==1:
            raise ValueError('Сначала запросите у информатора торговые документы.')
        documents=self.requests['trade']['documents']
        fresh=[d for d in documents if d not in progress['opened']]
        if 'find_trade_documents' not in progress['done']:
            order=list(self.steps)
            self._open(progress,documents,order.index(progress['step'])<order.index(self.requests['trade']['home']))
            progress['done'].append('find_trade_documents')
            progress['results']['find_trade_documents']='Копии торговой книги и объявления получены из конверта за картиной.'
            progress['receipts'].append({'event':'find_trade_documents','step':progress['step'],
                                         'documents':documents,'new_documents':fresh,'place':'Конверт за картиной'})

    @staticmethod
    def _sequence_messages(sequence,step,actions=()):
        messages=[]
        for index,turn in enumerate(sequence):
            messages.append({'role':'assistant','speaker':turn['speaker'],'text':turn['text'],'step':step,
                             'clip':turn.get('clip'),'speech':turn.get('speech'),'requests':[],
                             'actions':list(actions) if index==len(sequence)-1 else [],'job':None,
                             'todo':turn.get('todo',False)})
        return messages

    def _compare_passes(self, progress):
        if not {'false_pass','archive_pass'}<=set(progress['opened']):
            raise ValueError('Для сравнения сначала получите найденный пропуск и официальный образец.')
        if 'seals' not in progress['done']:
            action=next(a for a in self.catalog['optional_actions'] if a['id']=='seals')
            progress['done'].append('seals');progress['results']['seals']=action['result']
            progress['receipts'].append({'event':'seals','step':progress['step'],'documents':[],'new_documents':[]})

    def _receive_pei_dossier(self, progress):
        fresh='pei' not in progress['opened']
        if fresh and ('incident' not in progress['opened'] or 'find_pei' not in progress['optional_hints']
                      or self.steps[progress['step']]['chapter']==1):
            raise ValueError('Сначала получите журнал архива и спросите Алису о Пэй Мине или его досье.')
        if 'find_pei' not in progress['done']:
            self._open(progress,['pei'])
            progress['done'].append('find_pei')
            progress['results']['find_pei']='Досье Пэй Мина получено из найденного конверта.'
            progress['receipts'].append({'event':'find_pei','step':progress['step'],'documents':['pei'],
                                         'new_documents':['pei'] if fresh else []})

    def action(self, body):
        action = body.get('action')
        response_sequence=[]
        archive_request_repeated = False
        with self.lock, self.store.connect() as db:
            progress = self._load(db)
            previous = json.dumps(progress, sort_keys=True)
            game = self.store._game(db)
            if action == 'navigate':
                requested_step = {'worlds':'arrival','maks':'original','compare_passes':'find1','feast':'cooking','find5':'hot_tub','morning':'blessing','find9':'reveal'}.get(body.get('step'),body.get('step'))
                step = self.steps.get(requested_step)
                if not step:
                    raise ValueError('Неизвестный шаг')
                progress['step'] = step['id']
                game['chapter'] = step['chapter']
                waiting = (step['id']=='cooking' and 'feast_done' not in progress['done']) or (step['id']=='hot_tub' and 'returned' not in progress['done'])
                game['phase'] = 'paused' if waiting else 'active'
                game['epoch'] += 1
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            elif action == 'event' and body.get('event') == 'find1':
                if progress['step'] not in {'signal','find1'}:
                    raise ValueError('Конверт информатора получают на шаге его первого послания')
                parcel = next(a for a in self.steps['signal']['actions'] if a['id'] == 'find1')
                self._open(progress, parcel['documents'])
                self._open(progress, ['message1'])
                for marker in ['message1','find1']:
                    if marker not in progress['done']:
                        progress['done'].append(marker)
            elif action == 'event' and body.get('event') == 'message1':
                # An old open tab may still confirm only receipt of the message.
                if progress['step'] != 'signal':
                    raise ValueError('Это действие относится к первому посланию информатора')
                self._open(progress, ['message1'])
                if 'message1' not in progress['done']:
                    progress['done'].append('message1')
            elif action == 'event' and body.get('event')=='find_workshop_register':
                self._receive_workshop_register(progress)
            elif action == 'event' and body.get('event')=='find_trade_documents':
                self._receive_trade_documents(progress)
            elif action == 'event' and body.get('event') in parcel_hints.FIND_EVENTS:
                event = body['event']
                document = parcel_hints.FIND_EVENTS[event]
                if 'request:' + document not in progress['done'] or not parcel_hints.available(document, progress):
                    raise ValueError('Сначала запросите этот документ и дождитесь подсказки Алисы.')
                if document not in progress['opened']:
                    early = document in parcel_hints.DOSSIERS or list(self.steps).index(progress['step']) < list(self.steps).index(self.requests[document]['home'])
                    self._open(progress, [document], early)
                    progress['done'].append(event)
                    progress['results'][event] = 'Открыли конверт ' + HINT_PACKETS[document]['label'] + '.'
                    progress['receipts'].append({'step': progress['step'], 'event': event, 'documents': [document],
                                                 'new_documents': [document], 'place': HINT_PACKETS[document]['place']})
            elif action == 'event' and body.get('event')=='find_he_check':
                self._receive_he_check(progress)
            elif action == 'event' and body.get('event')=='find_pei':
                self._receive_pei_dossier(progress)
            elif action == 'event' and body.get('event')=='find_hua_dossier':
                if 'find2' not in progress['done']:
                    raise ValueError('Сначала найдите бабочку и рекламу.')
                if 'find_hua_dossier' not in progress['done']:
                    self._open(progress, ['hua'])
                    progress['done'].append('find_hua_dossier')
                    progress['results']['find_hua_dossier']='Досье Хуа Чэна получено из конверта 3.5.'
                    progress['receipts'].append({'event':'find_hua_dossier','step':progress['step'],
                                                 'documents':['hua'],'new_documents':['hua'],
                                                 'place':HINT_PACKETS['hua']['place']})
            elif action == 'event' and body.get('event')=='archive_sample':
                self._receive_archive_sample(progress)
            elif action == 'event' and body.get('event')=='seals':
                self._compare_passes(progress)
            elif action == 'event' and body.get('event')=='message3':
                if progress['step']!='find3':
                    raise ValueError('Новое сообщение информатора относится к поиску свадебной посылки.')
                # Compatibility with an old tab: no empty paper or extra wait.
            elif action == 'event':
                step = self.steps[progress['step']]
                event_id = body.get('event')
                reason = event_blockers(progress).get(event_id)
                if reason:
                    raise ValueError(reason)
                if event_id == 'papers_studied' and 'find1' not in progress['done']:
                    raise ValueError('Сначала получите конверт информатора на предыдущем шаге')
                if event_id == 'complaint_studied' and 'complaint' not in progress['opened']:
                    raise ValueError('Сначала найдите посылку и получите жалобу с квитанцией.')
                # Compatibility for an already-open old client: requesting the
                # record now sends the request, and never grants papers remotely.
                if step['id'] == 'theft' and event_id == 'blessing_record':
                    event_id = 'archive_request'
                index = next((i for i, e in enumerate(step['actions']) if e['id'] == event_id), None)
                if index is None:
                    raise ValueError('Это действие относится к другому шагу')
                event = step['actions'][index]
                archive_request_repeated = event_id == 'archive_request' and event_id in progress['done']
                # Внутри шага сначала находят предмет, затем исследуют его.
                if any(e['id'] not in progress['done'] for e in step['actions'][:index]):
                    raise ValueError('Сначала выполните предыдущее действие этого шага')
                if event['id'] == 'seals' and not {'false_pass','archive_pass'} <= set(progress['opened']):
                    raise ValueError('Для сравнения нужны найденный пропуск и официальный образец № 27.')
                final_events = {'message9', 'find9', 'name_revealed', 'message10', 'find10', 'threads', 'return_signed', 'open_final', 'verify_original', 'celebrated'}
                if event['id'] in final_events and 'accusation' not in progress['done']:
                    raise ValueError('Сначала подтвердите доказанное обвинение в главе «Совет»')
                if event['id'] in {'threads', 'return_signed', 'open_final', 'verify_original'} and 'find10' not in progress['done']:
                    raise ValueError('Сначала найдите финальную коробку и получите наружные документы')
                if event['id'] == 'celebrated' and 'verify_original' not in progress['done']:
                    raise ValueError('Сначала откройте коробку и подтвердите оригинал')
                if event['id'] == 'archive_sample':
                    self._receive_archive_sample(progress)
                elif event['id'] not in progress['done']:
                    self._open(progress, event['documents'])
                    progress['done'].append(event['id'])
                    if event['result']:
                        progress['results'][event['id']] = event['result']
                    if event['id'] == 'find2' and 'hua' not in progress['opened']:
                        response_sequence = [self._parcel_clue('hua', progress)]
                        progress['chat'] += self._sequence_messages(response_sequence, progress['step'])
                if step['id'] == 'theft' and event['id'] == 'case' and 'blessing_record' not in progress['done']:
                    progress['done'].append('blessing_record')
                    progress['results']['blessing_record'] = 'Справка о свитке и пропаже получена внутри посылки 2.1 вместе с журналом посещений архива.'
                if event['id'] in {'returned', 'feast_done'}:
                    game['phase'] = 'active'
                if event['id'] == 'kits':
                    game['intro_played'] = True
                    game['phase'] = 'active'
            elif action == 'request':
                request = self.requests.get(body.get('request'))
                if not request:
                    raise ValueError('Неизвестный запрос')
                if not request_available(request,progress):
                    reason=('Сначала найдите бабочку и её бирку, затем можно запросить исследование.' if request['id']=='expertise'
                            else 'Сначала получите сведения об этом участнике дела.' if request['id'].startswith('check_')
                            else 'Сначала получите след, по которому можно сделать этот запрос.')
                    raise ValueError(reason)
                reply = inquiry_reply(request['id'], progress['opened'])
                if reply:
                    progress['chat'].extend([
                        {'role':'user','text':request['label'],'step':progress['step']},
                        {'role':'assistant','speaker':'Алиса','text':reply,'step':progress['step']}])
                    progress['chat'] = progress['chat'][-160:]
                    documents = []
                elif request['id'] == 'archive_sample':
                    previous_request='request:archive_sample' in progress['done']
                    response_sequence=self._request_archive_sample(progress)
                    if response_sequence and not previous_request:
                        progress['chat']+=self._sequence_messages(response_sequence,progress['step'],['archive_sample'])
                    documents = None
                elif request['id']=='workshop':
                    response_sequence=self._request_workshop_register(progress)
                    if response_sequence:progress['chat']+=self._sequence_messages(response_sequence,progress['step'])
                    documents=None
                elif request['id']=='trade':
                    response_sequence=self._request_trade_documents(progress)
                    progress['chat']+=self._sequence_messages(response_sequence,progress['step'])
                    documents=None
                elif request['id'] in parcel_hints.REQUEST_DOCUMENTS:
                    response_sequence = [self._parcel_clue(request['id'], progress)]
                    progress['chat'] += self._sequence_messages(response_sequence, progress['step'])
                    documents = None
                elif request['id']=='check_he':
                    response_sequence=self._request_he_check(progress)
                    if response_sequence:progress['chat']+=self._sequence_messages(response_sequence,progress['step'])
                    documents=None
                else:
                    documents = request['documents']
                order = list(self.steps)
                early = order.index(progress['step']) < order.index(request['home'])
                awaiting_parcel = request['id'] == 'blessing' and 'case' not in progress['done']
                key = 'request:' + request['id']
                if documents is not None:
                    documents = [] if awaiting_parcel else documents
                    fresh = [d for d in documents if d not in progress['opened']]
                    self._open(progress, documents, early)
                    if key not in progress['done']:
                        progress['done'].append(key)
                        receipt = {'step':progress['step'], 'request':request['id'], 'documents':documents, 'new_documents':fresh}
                        if awaiting_parcel:
                            receipt['place'] = 'Запрос отправлен · ответ ведёт к архивной посылке 2.1'
                        progress['receipts'].append(receipt)
                if request['id'] == 'blessing' and 'archive_request' not in progress['done']:
                    progress['done'].append('archive_request')
                    record = next(e for e in self.steps['theft']['actions'] if e['id'] == 'archive_request')
                    progress['results']['archive_request'] = record['result']
            elif action == 'dossier' and body.get('document') in parcel_hints.DOSSIERS:
                response_sequence = [self._parcel_clue(body['document'], progress)]
                progress['chat'] += self._sequence_messages(response_sequence, progress['step'])
            elif action == 'dossier':
                doc = body.get('document')
                if doc not in {'pei', 'hua', 'he', 'qi'}:
                    raise ValueError('Неизвестное досье')
                if doc == 'pei' and 'pei' not in progress['opened']:
                    raise ValueError('Досье Пэй Мина получают из спрятанного конверта после вопроса Алисе и подтверждения находки. Сам запрос документ не выдаёт.')
                if not contact_known(doc,progress):
                    raise ValueError('Сначала получите документ, в котором появляется этот человек.')
                if doc == 'hua' and 'find2' not in progress['done']:
                    raise ValueError('Сначала найдите бабочку и рекламу.')
                self._open(progress, [doc], early=True)
                if doc == 'hua' and 'find_hua_dossier' not in progress['done']:
                    progress['done'].append('find_hua_dossier')
                    progress['results']['find_hua_dossier']='Досье Хуа Чэна получено из конверта 3.5.'
                    progress['receipts'].append({'event':'find_hua_dossier','step':progress['step'],
                                                 'documents':['hua'],'new_documents':['hua'],
                                                 'place':HINT_PACKETS['hua']['place']})
            elif action == 'note':
                value = body.get('text')
                if not isinstance(value, str) or not value.strip() or len(value) > 3000:
                    raise ValueError('Введите замечание до 3000 символов')
                progress['notes'].append({'step': progress['step'], 'text': value.strip(), 'created': time.time()})
            elif action == 'listen':
                clip = body.get('clip')
                if clip in OBSOLETE_AUDIO:raise ValueError('Эта запись больше не используется. Новая реплика пока доступна текстом.')
                if clip not in self.content.clips:
                    raise ValueError('Неизвестная запись')
                person=next((key for key,value in CONTACTS.items() if value['clip']==clip),None)
                if person and not contact_known(person,progress):
                    raise ValueError('Сначала получите сведения об этом собеседнике.')
                if clip=='A04' and self.content.clips[clip]['text']!=FIRST_CONTACT:
                    raise ValueError('Новая запись информатора ещё не подключена')
                if clip not in progress['listened']:
                    progress['listened'].append(clip)
                if clip == 'A01':
                    game['intro_played'] = True
                    game['phase'] = 'active'
            elif action == 'reset':
                progress = self.initial()
                game.pop('rehearsal_context',None)
                game.update({'chapter': 1, 'phase': 'idle', 'found': [], 'hypotheses': [], 'hints': {},
                             'last_job': None, 'clarification': None, 'pending': None})
                game['epoch'] += 1
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            else:
                raise ValueError('Неизвестное тестовое действие')
            known = {EVIDENCE[d] for d in progress['opened'] if d in EVIDENCE}
            if 'uv' in progress['done']:
                known.add('mark17')
            if 'case' in progress['done']:
                known.add('knot')
            game['found'] = sorted(set(game['found']) | known)
            if action in {'event', 'request', 'dossier'} and previous != json.dumps(progress, sort_keys=True):
                game['epoch'] += 1
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            game['revision'] += 1
            self.store._save(db, game)
            self._save(db, progress)
        result=self.state()
        if response_sequence:result['response_sequence']=response_sequence
        if archive_request_repeated:
            result['archive_request_repeated'] = True
        return result

    def ask(self, text):
        if not isinstance(text, str) or not text.strip() or len(text) > 1200:
            raise ValueError('Введите сообщение до 1200 символов')
        with self.lock:
            with self.store.connect() as db:
                progress = self._load(db)
                current = self.steps[progress['step']]
                game = self.store._game(db)
                holdings = inventory(progress)
                heard='A10' in progress['listened']
                contact=pei_contact_intent(text,progress['chat'],heard)
                vague=vague_document_question(text)
                topic=None if contact or vague or sample_question(text) else question_topic(text,progress['chat'])
                quick_reply=None
                document_reply=None
                reply_speech=None
                reply_actions=[]
                reply_requests=[]
                reply_sequence=[]
                reply_speaker='Алиса'
                reply_todo=False
                later=named_later_contact(text)
                query=normalize(text)
                prepared = late_answer(text, progress)
                hint_document = parcel_hints.requested_document(query)
                if hint_document:
                    try:
                        if hint_document == 'check_he':
                            reply_sequence = self._request_he_check(progress)
                        else:
                            reply_sequence = [self._parcel_clue(hint_document, progress)]
                    except ValueError as exc:
                        quick_reply = answer(str(exc))
                    else:
                        quick_reply = answer(reply_sequence[-1]['text'] if reply_sequence else 'Конверт с ресторанным счётом уже получен.')
                        self._save(db, progress)
                elif prepared:
                    reply_speaker, message, recording = prepared
                    if recording and not self.station_mode:
                        reply_speech = recording
                        reply_sequence = [self._speech_turn(recording)]
                    reply_todo = bool(recording and self.station_mode)
                    quick_reply = answer(message)
                elif gift_requester_question(text):
                    quick_reply=answer(GIFT_ORIGIN)
                elif ('мастерск' in query or 'торговый реестр' in query) and any(w in query for w in ['запрос','провер','пришл','предостав','получ','нужн']):
                    if not request_available(self.requests['workshop'],progress):
                        quick_reply=answer('Сначала найдите рекламу с бабочкой и обратитесь к Хуа Чэну.')
                    else:
                        reply_sequence=self._request_workshop_register(progress)
                        quick_reply=answer(reply_sequence[0]['text'] if reply_sequence else 'Реестр уже получен.')
                        reply_speaker='Информатор';reply_todo=False
                        self._save(db,progress)
                        game['epoch']+=1
                        db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
                elif trade_request(text):
                    if current['chapter']==1 or not request_available(self.requests['trade'],progress):
                        quick_reply=answer('Сначала получите сведения о лавке, чтобы запросить её торговые документы.')
                    else:
                        reply_sequence=self._request_trade_documents(progress)
                        quick_reply=answer(reply_sequence[0]['text']);reply_speaker='Информатор';reply_todo=any(turn.get('todo',False) for turn in reply_sequence)
                        self._save(db,progress)
                        game['epoch']+=1
                        db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
                elif current['id']=='fraud' and 'complaint' not in progress['opened'] and any(w in query for w in ['жалоб','фэн']):
                    quick_reply=answer('Сначала получите жалобу с квитанцией из посылки со свадебным даром Софи. Затем можно будет обсудить её содержание.')
                elif later and not contact_known(later,progress):
                    quick_reply=answer('В полученных материалах этот человек пока не появляется. Продолжим по найденным документам; новых собеседников предложу, когда появится основание к ним обратиться.')
                elif later and not any(word in query for word in ['провер','алиби','сравн']) and any(word in query for word in ['расспрос','опрос','спроси','послуш','показани','свяж','поговор','позов','вызов','повтор','включи']):
                    recording=CONTACTS[later]['clip']
                    meta=self.content.clips[recording]
                    reply_sequence=[{'id':'contact:'+later,'kind':'cue','speaker':'Алиса','text':'Передаю записанное сообщение собеседника.'},
                                    {'id':recording,'clip':recording,'kind':'clip','speaker':meta['role'],'text':meta['text'],'url':'/api/audio/'+recording,'recorded':True}]
                    if recording not in progress['listened']:progress['listened'].append(recording)
                    self._save(db,progress)
                    quick_reply=answer(meta['text']);reply_speaker=meta['role']
                elif contact:
                    if current['chapter']==1 or not ('incident' in progress['opened'] or 'find1' in progress['done']):
                        quick_reply=answer('Сначала получите журнал архива, чтобы понять, к кому и с какими вопросами обращаться.')
                    elif contact=='followup' or (contact=='call' and heard):
                        quick_reply=answer(PEI_RECORDED_ONLY)
                    else:
                        if 'contact_pei' not in progress['optional_hints']:progress['optional_hints'].append('contact_pei')
                        clip=self.content.clips['A10']
                        link=self._speech_turn('alice_pei_contact') if contact!='repeat' else {'id':'repeat:A10','kind':'cue','speaker':'Алиса','text':'Повторяю записанное сообщение Пэй Мина.'}
                        reply_sequence=[link,
                                        {'id':'A10','kind':'clip','clip':'A10','speaker':'Пэй Мин',
                                         'text':clip['text'],'url':'/api/audio/A10','recorded':True}]
                        quick_reply=answer(clip['text']);reply_speaker='Пэй Мин'
                        if 'A10' not in progress['listened']:progress['listened'].append('A10')
                        self._save(db,progress)
                elif vague:
                    quick_reply=answer('Уточните, о какой бумаге речь: о пропуске № 27 или архивной части грузового талона № 94?' if 'find1' in progress['done'] else 'Уточните название документа, о котором спрашиваете.')
                elif topic=='clarify':
                    quick_reply=answer('Чьё досье ты хочешь найти? Назови, о ком речь.')
                elif topic=='pei':
                    if 'pei' in progress['opened']:
                        quick_reply=answer('Пэй Мин — бог войны. Его досье уже у вас: откройте полученный документ.')
                    elif 'incident' not in progress['opened'] or current['chapter']==1:
                        quick_reply=answer('Пэй Мин — бог войны. Сначала получите и изучите журнал посещений архива, затем можно будет найти его досье.')
                    else:
                        quick_reply=answer(PEI_INTRO)
                        reply_speech='alice_pei_dossier'
                        reply_actions=['find_pei']
                        if 'find_pei' not in progress['optional_hints']:
                            progress['optional_hints'].append('find_pei')
                            self._save(db,progress)
                            game['epoch']+=1
                            db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
                elif sample_question(text):
                    if 'find1' not in progress['done']:
                        quick_reply=answer('Пока найденного пропуска у вас нет. Сначала получите бумаги информатора, затем можно будет выбрать проверку.')
                    elif 'archive_pass' not in progress['opened'] and sample_request(text):
                        reply_sequence=self._request_archive_sample(progress)
                        quick_reply=answer(reply_sequence[-1]['text']);reply_speaker=reply_sequence[-1]['speaker']
                        reply_actions=['archive_sample'];self._save(db,progress)
                    elif 'archive_pass' not in progress['opened']:
                        quick_reply=answer(SAMPLE_GUIDANCE)
                        reply_requests=['archive_sample']
                    else:
                        quick_reply=answer(COMPARE_GUIDANCE)
                        if 'seals' not in progress['done']:reply_actions=['seals']
                if quick_reply is None:
                    from .document_answers import document_answer
                    document_reply=document_answer(text,progress['opened'])
                    if document_reply:
                        quick_reply=answer(document_reply['text']);reply_speaker=document_reply['speaker']
                        reply_todo=document_reply.get('todo',False)
                        if not self.station_mode and current['id']=='fraud':
                            recorded=self._local_document_recording(document_reply['text'])
                            if recorded:
                                reply_sequence=[recorded];reply_todo=False
                        if self.station_mode:
                            from .voice_skill import DOCUMENT_RECORDINGS
                            sounds_path=self.cfg.runtime / 'scene-sounds.json'
                            sounds=json.loads(sounds_path.read_text()) if sounds_path.exists() else {}
                            recorded_key=DOCUMENT_RECORDINGS.get(document_reply['text'])
                            if recorded_key and recorded_key in sounds:
                                reply_todo=False
                        asked_marker='asked:'+document_reply['topic']
                        if asked_marker not in progress['optional_hints']:
                            progress['optional_hints'].append(asked_marker);self._save(db,progress)
                holdings=inventory(progress)
                for holder in holdings['participants'] + [holdings['shared']]:
                    holder['items'] = [self.catalog['items'][i]['title'] for i in holder['items']]
                    holder['documents'] = [self.catalog['documents'][d]['title'] for d in holder['documents']]
                game['rehearsal_context'] = {
                    'role':'Алиса в тестовом прогоне', 'step_id':current['id'], 'title':current['title'],
                    'story':current['story'],
                    'known_characters':[CONTACTS[key]['name'] for key in available_contacts(progress)],
                    'narrative_roles': {
                        'Алиса':'Представляет глашатая. После выдачи Кати обещает помощь, объясняет мир, что у каждой в конверте и почему ей достался свой артефакт. Делает это, пока открывают свёртки. Личные конверты открываются сразу. Во второй главе помогает Кате отправить запрос; канцелярия отвечает отдельно, документы получают после поиска посылки 2.1.',
                        'Глашатай Небесной канцелярии':'Мужской голос официальных посланий. Объясняет предысторию свадебного дара и зачем нужны все четыре участницы. Свиток пропал до вручения Софи. До выдачи свёртков он уже объявил пропажу. Мировое устройство поясняет Алиса.',
                        'Дежурный Небесной канцелярии':'Во второй главе подтверждает полномочия Линвэнь и отвечает на её запрос. Сообщает о доставленной архивной посылке 2.1 и даёт загадку для её поиска. Озвучивается тем же голосом Stanislav, что и глашатай.',
                        'Софи':'Невеста и владелица пропавшего свитка. У неё красная нить; справка о свитке и пропаже получается группой по запросу Кати. Её парная красная нить приготовлена как личный знак получательницы и позже помогает опознать упаковку по узлам вместе с документами.',
                        'Катя / Линвэнь':'Получила личный служебный пропуск Линвэнь, запрашивает справку о свитке и пропаже и другие записи. Курьерский образец № 27 — отдельная улика. Выдаёт документы, заверяет запросы и акт. Не решает дело за группу.',
                        'Марианна / Повелитель Ветра':'Помогает с посланиями; словарь духовной сети на вкладке веера используется для расшифровки.',
                        'Элиза / Повелительница Дождя':'Проверяет предметы и следы по инструкции эксперта с помощью амулета духовного света.',
                    },
                    'gift_requesters':'Подруги Софи',
                    'warehouse_witness':KEEPER_STATEMENT if 'read_moon_documents' in progress['done'] else None,
                    'archive_parcel':{'request_sent':'archive_request' in progress['done'], 'received':'case' in progress['done']},
                    'archive_sample':{'eligible':'find1' in progress['done'], 'requested':'request:archive_sample' in progress['done'],
                                      'received':'archive_pass' in progress['opened'],
                                      'delivery_hint':None},
                    'pei_dossier':{'journal_received':'incident' in progress['opened'],
                                   'hint_received':'find_pei' in progress['optional_hints'],'received':'pei' in progress['opened']},
                    'setting':current['setting'], 'task':current['task'], 'next_when':current['next_when'],
                    'completed_actions':[a['label'] for a in current['actions'] if a['id'] in progress['done']],
                    'available_documents':[{'id':d,'title':self.catalog['documents'][d]['title']} for d in progress['opened']],
                    'inventory':holdings,
                    'recent_chat':[{'role':m['role'],'text':m['text'],'step':m.get('step')} for m in progress['chat'][-16:]],
                }
                self.store._save(db, game)
            result = quick_reply or self.dialog._handle({'request': {'type': 'SimpleUtterance', 'original_utterance': text}},
                                         'test:' + secrets.token_hex(12), time.monotonic())
            reply = result['response']['text']
            clip = next((c['id'] for c in self.content.clips.values() if c['text'] == reply), None)
            if clip in OBSOLETE_AUDIO:
                reply_todo=True;reply_speaker='Информатор';clip=None
            pending_job = self.store.job()
            waiting = 'Ответ готов' in reply and bool(pending_job and pending_job['status']=='running')
            job_id = pending_job['id'] if waiting else None
            with self.store.connect() as db:
                progress = self._load(db)
                query = normalize(text)
                suggested = []
                if any(w in query for w in ['образец','образц','эталон']) and any(w in query for w in ['пропуск','курьер','27']):
                    suggested.append('archive_sample')
                if any(w in query for w in ['проверь', 'проверить', 'запрос', 'выписк', 'покажи', 'получить']):
                    for word, request in [('свит', 'blessing'), ('благословен', 'blessing'), ('бабоч', 'expertise'), ('экспертиз', 'expertise'), ('мастерск', 'workshop'),
                                          ('торгов', 'trade'), ('груз', 'shipment'), ('пломб', 'shipment'),
                                          ('встреч', 'observation'), ('наблюдени', 'observation'), ('маршрут', 'observation'),
                                          ('склад', 'warehouse'), ('хуа чэн', 'check_hua'), ('пэй мин', 'check_pei'),
                                          ('хэ сюан', 'check_he'), ('ци жун', 'check_qi')]:
                        if word in query and request not in suggested:
                            suggested.append(request)
                if quick_reply:suggested=reply_requests
                suggested=[key for key in suggested if key in self.requests and request_available(self.requests[key],progress)]
                messages=self._sequence_messages(reply_sequence,progress['step'],reply_actions) if reply_sequence else [{'role':'assistant','speaker':reply_speaker,'text':reply,'clip':clip,'requests':suggested,'step':progress['step'],'job':job_id,'actions':reply_actions,'speech':reply_speech,'todo':reply_todo}]
                progress['chat'].extend([{'role':'user','text':text,'step':progress['step']}]+messages)
                progress['chat'] = progress['chat'][-160:]
                self._save(db, progress)
        result.pop('version', None)
        result['response'].pop('tts', None)
        result['clip'] = clip
        result['waiting'] = waiting
        result['job_id'] = job_id
        result['speech'] = reply_speech
        result['speaker'] = reply_speaker
        result['todo'] = reply_todo
        if document_reply:
            result['document_topic'] = document_reply['topic']
            if self.station_mode:
                from .voice_skill import DOCUMENT_RECORDINGS
                key=DOCUMENT_RECORDINGS.get(document_reply['text'])
                sounds_path=self.cfg.runtime / 'scene-sounds.json'
                sounds=json.loads(sounds_path.read_text()) if sounds_path.exists() else {}
                if key and key in sounds:
                    result['document_recording']=key
        if reply_sequence:result['sequence']=reply_sequence
        return result

    def poll(self, job_id):
        if not isinstance(job_id,str) or not job_id or len(job_id)>100:
            raise ValueError('Неизвестный вопрос')
        with self.lock:
            result = self.dialog._job_reply(job_id)
            text = result['response']['text']
            job = self.store.job(job_id)
            waiting = bool(job and job['status']=='running')
            clip = next((c['id'] for c in self.content.clips.values() if c['text']==text),None)
            if not waiting:
                with self.store.connect() as db:
                    progress = self._load(db)
                    for message in reversed(progress['chat']):
                        if message.get('job')==job_id and message['role']=='assistant':
                            message.update({'text':text,'clip':clip})
                            break
                    self._save(db,progress)
            return {'response':result['response'],'waiting':waiting,'job_id':job_id,'clip':clip}

    def document_path(self, key):
        doc = self.catalog['documents'].get(key)
        if not doc:
            raise ValueError('Документ не найден')
        with self.store.connect() as db:
            role_card = key in {d for p in self.catalog['participants'] for d in [p['portrait'], p['role_document']]}
            if key not in self._load(db)['opened'] and not role_card:
                raise ValueError('Этот документ ещё не получен в прогоне')
        if key in PRINTED_FILES or key in CARD_IDS:
            return printed_image(self.cfg.root, key)
        return self.cfg.root / 'app/assets/handouts' / doc['image']

    def speech_path(self, key):
        if key not in SPEECH:
            from .voice_skill import DOCUMENT_RECORDINGS
            if key in DOCUMENT_RECORDINGS.values():
                with self.store.connect() as db: progress=self._load(db)
                if self.steps[progress['step']]['chapter']==1:raise ValueError('Запись пока недоступна')
                for text, recording_key in DOCUMENT_RECORDINGS.items():
                    if recording_key==key and self._local_document_recording(text):
                        return self.cfg.root/'app/assets/scene-speech'/(key+'.mp3')
        if key not in SPEECH:
            raise ValueError('Неизвестная реплика имитации')
        if not SPEECH[key].get('recording_ready',True):
            raise ValueError('Новая реплика ещё не записана')
        if key=='alice_pei_dossier':
            with self.store.connect() as db:
                progress=self._load(db)
            if 'incident' not in progress['opened'] or 'find_pei' not in progress['optional_hints']:
                raise ValueError('Сначала получите журнал и спросите о Пэй Мине')
        if key in {'alice_pei_contact','alice_archive_sample_request','chancellery_sample_reply'}:
            with self.store.connect() as db:progress=self._load(db)
            allowed=('contact_pei' in progress['optional_hints']) if key=='alice_pei_contact' else ('request:archive_sample' in progress['done'])
            if not allowed or self.steps[progress['step']]['chapter']==1:raise ValueError('Сначала обратитесь к нужному собеседнику')
        return self.cfg.root / 'app/assets/scene-speech' / (key + '.mp3')
