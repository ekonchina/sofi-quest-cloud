from pathlib import Path
import json
import re
from .friends_gifts import GIFT_ORIGIN, OBSOLETE_AUDIO, RETIRED_CLIPS, ORIGINAL_HINT
from .archive_documents import brief_text, journal_text
from .informant_note import FIRST_CONTACT

ARCHIVE_SAMPLE_MARKER = 'НЕБЕСНАЯ КАНЦЕЛЯРИЯ · АРХИВ\n'

ALICE_INTRO = ('Софи, я на минутку прерву музыку. Для тебя пришло личное послание из Небесных чертогов. '
               'Его просили передать, когда вы с подругами соберётесь вместе. Вы как раз все здесь. '
               'Передаю слово глашатаю Небесной канцелярии.')
ALICE_HELP = ('Я останусь с вами на связи. Если во время поисков встретится незнакомое имя или понадобится помощь, спросите меня. '
              'А сейчас разворачивайте свёртки. Доставайте карточки и открывайте конверты с вашими материалами. '
              'Пока вы знакомитесь со своими наборами, я расскажу о мире, из которого пришло послание.')

CHAPTERS = [
    (1, "Личное послание для Софи", ["A01", "A02"]),
    (2, "Архивная запись и материалы дела", ["A03"]),
    (3, "Первый поиск", ["A04"]),
    (4, "Приготовления и пир", ["A05", "A06", "A07"]),
    (5, "Показания и свадебные дары", ["A08", "A09", "A10", "A11", "A12", "A17"]),
    (6, "Закрытый архив", ["A19", "A20"]),
    (7, "Заключение совета", ["A21", "A23"]),
    (8, "Возвращение оригинала", ["A24"]),
]
TITLES = {
    "A01": "Начало игры", "A02": "Знакомство с тремя мирами", "A03": "Объявить кражу",
    "A04": "Первое сообщение информатора", "A05": "Пауза на приготовление пира", "A06": "Тост Пэй Мина",
    "A07": "Дар с мозаикой", "A08": "О сомнительных благословениях", "A09": "Показания Хуа Чэна",
    "A10": "Показания Пэй Мина", "A11": "Показания Хэ Сюаня", "A12": "Показания Ци Жуна",
    "A15": "Деликатный свадебный дар", "A16": "Эликсир очарования",
    "A17": "Пауза на Небесный источник", "A18": "Архив и обрыв связи", "A18_short": "Архив: сведения уже получены",
    "A19": "Ремесленник — по запросу", "A20": "Индекс торгового наблюдения", "A21": "Вопросы совета",
    "A22": "Благодарность Хуа Чэна", "A23": "Раскрытие имени Инь Юя", "A24": "Открыть хранилище",
    "A25": "Поздравление Се Ляня", "A26": "Утренняя реплика",
}


def normalize(text):
    text = text.lower().replace("ё", "е")
    for a, b in [("двадцать семь", "27"), ("девяносто четыре", "94"), ("семнадцать", "17")]:
        text = text.replace(a, b)
    return re.sub(r"[^а-яa-z0-9]+", " ", text).strip()


class Content:
    def facts_for_state(self, state):
        context = state.get('rehearsal_context')
        if context is None:
            return self.case['facts']
        available = {d['id'] for d in context.get('available_documents', [])}
        from .rehearsal_data import DOCUMENTS
        papers=json.loads((self.root/'app/assets/handouts/text.json').read_text())
        facts = []
        for fact in self.case['facts']:
            if fact['id'] == 'P03':
                # The printed page combines papers issued at different stages.
                record, sample = fact['text'].split(ARCHIVE_SAMPLE_MARKER, 1)
                sample = sample.split('КОНТРОЛЬНЫЕ ОТТИСКИ', 1)[0]
                sections = ([record] if 'passport' in available else []) + ([sample] if 'archive_pass' in available else [])
                if not sections:
                    continue
                facts.append({**fact, 'text':'\n'.join(sections)})
            elif fact['id']=='P07':
                papers=json.loads((self.root/'app/assets/handouts/text.json').read_text())
                parts=[papers[key] for key in ['pei','hua'] if key in available]
                facts.append({**fact,'text':'Пэй Мин — бог войны.\n'+'\n'.join(parts)})
            elif re.fullmatch(r'P\d+',fact['id']):
                page=int(fact['id'][1:])
                parts=[papers[key] for key,doc in DOCUMENTS.items()
                       if key in available and doc['source']=='handouts' and doc['page']==page and key in papers]
                if page == 14 and 'workshop' in available:
                    parts.append(papers['workshop'])
                if parts:facts.append({**fact,'text':'\n'.join(parts)})
            elif fact['id'] not in {'SOLUTION','PREPARATION'}:
                facts.append(fact)
        for key in ('intercept','waybill','message10'):
            if key in available:
                facts.append({'id':key.upper(),'source':DOCUMENTS[key]['title'],'text':papers[key]})
        if context.get('warehouse_witness'):
            facts.append({'id':'KEEPER','source':'Показание кладовщика','text':context['warehouse_witness']})
        if 'he_receipt' in available:
            facts.append({'id':'HE_RECEIPT','source':'Ресторанный счёт Хэ Сюаня','text':papers['he_receipt']})
        return facts

    def __init__(self, root, runtime=None):
        self.root = Path(root)
        manifest = json.loads((self.root / "audio/elevenlabs_production.json").read_text())
        self.case = json.loads((self.root / "app/data/case.json").read_text())
        if not any(f['id']=='GIFT_ORIGIN' for f in self.case['facts']):
            self.case['facts'].append({'id':'GIFT_ORIGIN','source':'Согласованная предыстория','text':GIFT_ORIGIN})
        if not any(f['id']=='P07' for f in self.case['facts']):
            papers=json.loads((self.root/'app/assets/handouts/text.json').read_text())
            self.case['facts'].append({'id':'P07','source':'Раздатка 6.3, страница 7',
                                      'text':papers['pei']+'\n'+papers['hua']})
        if not any(f['id']=='P08' for f in self.case['facts']):
            papers=json.loads((self.root/'app/assets/handouts/text.json').read_text())
            self.case['facts'].append({'id':'P08','source':'Раздатка 6.3, страница 8',
                                      'text':papers['he']+'\n'+papers['qi']})
        for fact in self.case['facts']:
            if fact['id'] == 'P03':
                sample = fact['text'].split(ARCHIVE_SAMPLE_MARKER, 1)[1]
                fact['text'] = brief_text()+'\n'+ARCHIVE_SAMPLE_MARKER+sample
            elif fact['id'] == 'P05':
                fact['text'] = journal_text()
        sounds = (Path(runtime) if runtime else self.root / '.runtime') / 'sounds.json'
        self.sounds = json.loads(sounds.read_text()) if sounds.exists() else {}
        self.clips = {}
        for job in manifest["jobs"]:
            variant = next(v for v in job["variants"] if v["take"] == 1)
            path = (self.root / "audio" / variant["playback_file"]).resolve()
            if not path.is_relative_to((self.root / "audio").resolve()) or not path.is_file():
                raise ValueError("Не найден аудиофайл " + job["id"])
            chapter = next((n for n, _, ids in CHAPTERS if job["id"] in ids), None)
            self.clips[job["id"]] = {
                "id": job["id"], "title": TITLES.get(job["id"], f"{job.get('task', '')}: уровень {job.get('level', '')}"),
                "text": job["text"], "kind": job["kind"], "role": ('Глашатай Небесной канцелярии' if job['role'] == 'host' else manifest["cast"][job["role"]]["character"]),
                "chapter": chapter, "duration": variant["duration_seconds"], "path": path,
                "task": job.get("task"), "level": job.get("level"), "sha256": variant["sha256"],
            }
        if len(self.clips) != 53 or "A14" in self.clips:
            raise ValueError("Неверный состав озвучки")
        for key in OBSOLETE_AUDIO:self.clips[key]['recording_ready']=False
        self.clips['H09_L2']['text']=ORIGINAL_HINT

    def public(self):
        clips=[]
        for clip in self.clips.values():
            if clip['id'] in RETIRED_CLIPS:continue
            public={k:v for k,v in clip.items() if k not in {'path','sha256'}}
            if clip['id']=='A04':
                public['recording_ready']=clip['text']==FIRST_CONTACT
                if not public['recording_ready']:
                    public.update({'text':FIRST_CONTACT,'url':None,'title':'Первое сообщение информатора · новая запись в TODO'})
            clips.append(public)
        return {
            "chapters": [{"id": n, "title": title, "clips": ids} for n, title, ids in CHAPTERS],
            "clips": clips,
            "evidence": self.case["evidence"], "hints": self.case["hints"],
        }

    def evidence_matches(self, text):
        text = normalize(text)
        return [e for e in self.case["evidence"] if any(normalize(a) in text for a in e["aliases"])]

    def hint_match(self, text):
        text = normalize(text)
        return next((h for h in self.case["hints"] if any(normalize(a) in text for a in h["aliases"])), None)

    def tts(self, clip_id):
        if clip_id in OBSOLETE_AUDIO:raise ValueError('Эта запись заменена; пока доступен согласованный текст.')
        if clip_id in {"H09_L2", "H09_L3"}:
            # The previously uploaded recordings use superseded clues.
            return self.clips[clip_id]["text"]
        value = self.sounds.get(clip_id, "")
        if not re.fullmatch(r"dialogs-upload/[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+\.opus", value):
            raise ValueError("Звук ещё не загружен в навык")
        speaker = f'<speaker audio="{value}">'
        return f"{ALICE_INTRO} {speaker} {ALICE_HELP}" if clip_id == "A01" else speaker
