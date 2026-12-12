"""Полный порядок уже согласованных реплик, записей и действий теста."""
import json
from .late_investigation import OBSERVATION_REPLY, KEEPER_INTRO, KEEPER_STATEMENT, ROUTE_OFFER, REVEAL, MEETING_REPLY, QUESTIONS
from .content import ALICE_INTRO, ALICE_HELP
from .packages import package_label, game_package_label
from . import parcel_hints
from .informant_note import FIRST_CONTACT, BUTTERFLY_CONTACT
from .pei_dossier import PEI_SPOKEN
from .discovery import STUDY_CUE
from .contacts import PEI_CONTACT,SAMPLE_FORWARD,SAMPLE_REPLY,CONTACT_CUE
from .cooking import ALICE_COOKING_INTRO, COOKING_ACTION
from .friends_gifts import XIE_LIAN_BLESSING, MORNING_MESSAGE
from .complaint_parcel import (COMPLAINT_CONTACT, PARCEL_ACTION, complaint_study_text,
                               TRADE_REPLY, TRADE_REPEAT, TRADE_HIDE)

HERALD_OPENING = ('Софи, к твоей свадьбе приготовили свиток с благословением. Но прежде, чем его успели тебе вручить, свиток пропал. '
                  'Я приглашаю тебя и твоих подруг в Небесные чертоги. Прошу вас вместе выяснить, кто забрал свиток, и вернуть его к свадьбе. '
                  'Для поисков вам понадобятся доступ к небесным архивам, связь между мирами и умение читать следы. '
                  'Поэтому на время вашего поручения я наделяю подруг Софи полномочиями трёх небожителей. '
                  'Катя, отныне ты — Линвэнь, хранительница небесных архивов. По твоему запросу канцелярия предоставит свои записи. '
                  'Ты сможешь получать документы и проверять, что происходило в архиве. '
                  'Марианна, ты — Повелитель Ветра. Тебе я вверяю послания духовной сети. '
                  'Если придёт зашифрованное сообщение, тебе предстоит прочесть его для подруг. '
                  'Элиза, ты — Повелительница Дождя. Тебе я поручаю исследовать то, что вы найдёте. '
                  'В твоём распоряжении будет духовный свет, при котором проступают скрытые следы. '
                  'Софи, когда поиски приведут вас к свитку, тебе предстоит вместе с подругами проверить находку и принять свадебное благословение. '
                  'Ваши личные свёртки уже доставлены.')

ALICE_WORLD = ('Мы с вами сейчас в мире людей. Небожители называют его смертным миром. '
               'Сами они живут в небесном мире — в Небесных чертогах. У каждого небожителя есть свои обязанности, '
               'а Небесная канцелярия принимает обращения и хранит записи. '
               'Есть ещё призрачный мир. Призрачным городом правит Хуа Чэн. Его знак — серебряные бабочки. '
               'Особенно дорог ему Се Лянь, один из небожителей. '
               'Даже находясь в разных мирах, можно услышать друг друга. Для этого существует духовная сеть. '
               'Через неё передают вести, задают вопросы и получают ответы. '
               'Так вы сможете связываться с теми, чья помощь понадобится во время поисков.')

ALICE_ARTIFACTS = ('Софи, у тебя красная нить с двумя узлами. К свадебному свитку прикрепили такую же, '
                   'а для тебя канцелярия приготовила парный образец. Узлы на обеих нитях завязаны одинаково. '
                   'Сохрани свою нить. Когда появится находка, похожая на пропавший свиток, ты сможешь сравнить узлы. '
                   'А сведения о самом благословении мы получим из архива.\n\n'
                   'Катя, в твоём конверте служебный пропуск Линвэнь. Он подтверждает твоё право обращаться к небесным архивам. '
                   'Когда начнём разбирать дело, предъяви его и запроси запись о пропавшем свитке. '
                   'В папке у тебя три готовых бумажных оттиска. Они понадобятся для сравнения печати на документах, '
                   'заверения архивного запроса и оформления возврата.\n\n'
                   'Марианна, у тебя веер духовной сети. Возьми конверт, закреплённый снаружи его чехла. '
                   'Внутри словарь: он поможет прочесть сообщение, если вместо слов в нём окажутся пары цифр. '
                   'Держи словарь вместе с веером — он ещё пригодится.\n\n'
                   'Элиза, у тебя амулет духовного света и конверт с инструкцией эксперта. '
                   'Амулетом можно осветить найденный предмет и посмотреть, не проступит ли скрытая метка. '
                   'Инструкция подскажет, как провести осмотр и запросить заключение службы экспертизы.\n\n'
                   'Теперь спокойно прочитайте свои карточки и рассмотрите материалы. '
                   'Когда все будут готовы, перейдём к делу и запросим первую архивную запись.')

ALICE_CASE = 'Через духовную сеть можно передать обращение, запросить сведения и задать уточняющий вопрос. Я помогу вам связаться с нужным собеседником. Говорите своими словами — достаточно объяснить, к кому обращаетесь и что хотите узнать.\n\nКатя, у тебя есть пропуск Линвэнь. Попробуй запросить в Небесной канцелярии сведения о свадебном благословении Софи.'

CHANCELLERY_REPLY = ('Линвэнь, ваши полномочия подтверждены. Выписка о свадебном благословении Софи подготовлена. '
                     'К ней приложены документы об исчезновении свитка.\n\n'
                     'Запечатанная архивная посылка уже доставлена в ваш дом. Найдите зелёного хранителя света рядом с местом отдыха. '
                     'Посылка ждёт у его основания.')

SPEECH = {
    key: {'speaker': 'Алиса · тестовая запись', 'text': text,
          'provider': 'ElevenLabs', 'voice': 'Alisa - Warm & Calm Storyteller', 'recording_ready':True}
    for key, text in [('alice_intro', ALICE_INTRO), ('alice_help', ALICE_HELP), ('alice_world', ALICE_WORLD)]
}
SPEECH.update({
    'answer_chancellery_package': {'speaker': 'Дежурный Небесной канцелярии', 'text': 'В архивной справке указано, что свиток Софи в штатной упаковке весил сто восемьдесят граммов и был перевязан красной нитью. Сверьте эти сведения с накладной и корешком талона. Для окончательной проверки потребуется осмотреть находку.', 'voice': 'Stanislav - Deep, Empathetic and Warm', 'provider': 'ElevenLabs', 'recording_ready': True},
    'answer_informant_feng': {'speaker': 'Информатор', 'text': 'Фэн — имя, которым продавец подписался в квитанции лавки «Счастье с небес». Та же подпись есть в торговой книге и в перехваченном письме посреднику по партии двадцать четыре. По одной подписи я не могу установить, кто он и где его искать. Сведения о встрече с посредником могут помочь узнать больше.', 'voice': 'Ivan - Warm Russian Conversational', 'provider': 'ElevenLabs', 'recording_ready': True},
    'answer_informant_middleman': {'speaker': 'Информатор', 'text': 'Посредник согласовал с Фэном заказ партии двадцать четыре и должен был проверить образец. Его имя пока не указано в ваших документах. Сообщите мне место, время и условный знак из расшифрованного письма. Я запрошу записи торгового наблюдения, чтобы найти нужную встречу.', 'voice': 'Ivan - Warm Russian Conversational', 'provider': 'ElevenLabs', 'recording_ready': True},
    'informant_terrace_gift': {'speaker':'Информатор','text':'Софи, подруги приготовили для тебя подарок. Курьер Небесной канцелярии оставил его в павильоне вечерних фонарей. Выйди за стеклянную дверь и загляни под ближайший к порогу стул. Там тебя ждёт свёрток с моей убывающей луной.','provider':'ElevenLabs','voice':'Ivan','recording_ready':True},
    'chancellery_morning': {'speaker':'Небесная канцелярия','text':MORNING_MESSAGE,'provider':'ElevenLabs',
        'voice':'Stanislav - Deep, Empathetic and Warm','recording_ready':False,'todo_label':'TODO · Канцелярия: утреннее завершение'},
    'informant_workshop_full': {'speaker':'Информатор','text':'По вашему запросу торговая инспекция подготовила копию полного реестра мастерской. Запечатанный конверт со знаком убывающей луны ждёт вас за рыжим диваном в ваших общих покоях. Найдите и откройте его.','provider':'ElevenLabs','voice':'Ivan','recording_ready':True},
    'informant_he_check': {'speaker':'Информатор','text':'Я добыл ресторанный счёт Хэ Сюаня. Ищите знак убывающей луны там, где хранится прохлада для вашего пира.','provider':'ElevenLabs','voice':'Ivan','recording_ready':True},
    'informant_trade_documents': {'speaker':'Информатор','text':TRADE_REPLY,'provider':'ElevenLabs',
        'voice':'Ivan','recording_ready':True},
    'informant_trade_hide': {'speaker':'Информатор','text':TRADE_HIDE,'provider':'ElevenLabs',
        'voice':'Ivan','recording_ready':True},
    'informant_trade_repeat': {'speaker':'Информатор','text':TRADE_REPEAT,'provider':'ElevenLabs',
        'voice':'Ivan','recording_ready':True},
    'informant_complaint_parcel': {'speaker':'Информатор','text':COMPLAINT_CONTACT,'provider':'ElevenLabs',
                                  'voice':'Ivan','recording_ready':True},
    'informant_butterfly': {'speaker':'Информатор','text':BUTTERFLY_CONTACT,'provider':'ElevenLabs',
                            'voice':'Ivan - Warm Russian Conversational','recording_ready':True},
    'alice_cooking_intro': {'speaker':'Алиса','text':ALICE_COOKING_INTRO,'provider':'ElevenLabs',
                             'todo_label':'TODO · Алиса: предложить перерыв на ужин и совместное приготовление пира',
                             'voice':'Alisa - Warm & Calm Storyteller','recording_ready':False},
    'alice_pei_contact': {'speaker':'Алиса','text':PEI_CONTACT,'provider':'ElevenLabs',
                         'todo_label':'TODO · Алиса: передать обращение Пэй Мину перед готовой записью A10',
                         'voice':'Alisa - Warm & Calm Storyteller','recording_ready':False},
    'alice_archive_sample_request': {'speaker':'Алиса','text':SAMPLE_FORWARD,'provider':'ElevenLabs',
                                    'todo_label':'TODO · Алиса: перенаправить запрос образца пропуска в Небесную канцелярию',
                                    'voice':'Alisa - Warm & Calm Storyteller','recording_ready':False},
    'chancellery_sample_reply': {'speaker':'Дежурный Небесной канцелярии','text':SAMPLE_REPLY,'provider':'ElevenLabs',
                                    'todo_label':'Дежурный канцелярии: ответ на запрос; образец в конверте под краем ковра в большой комнате',
                                    'voice':'Stanislav - Deep, Empathetic and Warm','recording_ready':True},
    'alice_pei_dossier': {'speaker':'Алиса · тестовая запись', 'text':PEI_SPOKEN,
                          'provider':'ElevenLabs','voice':'Alisa - Warm & Calm Storyteller','recording_ready':True},
    'herald_opening': {'speaker': 'Глашатай Небесной канцелярии', 'text': HERALD_OPENING,
                       'provider': 'ElevenLabs', 'voice': 'Stanislav - Deep, Empathetic and Warm', 'recording_ready':True},
    'alice_case': {'speaker': 'Алиса · тестовая запись', 'text': ALICE_CASE,
                   'provider':'ElevenLabs', 'voice':'Alisa - Warm & Calm Storyteller', 'recording_ready':True},
    'chancellery_reply': {'speaker':'Дежурный Небесной канцелярии', 'text':CHANCELLERY_REPLY,
                         'provider':'ElevenLabs', 'voice':'Stanislav - Deep, Empathetic and Warm', 'recording_ready':True},
    'alice_artifacts': {'speaker':'Алиса · тестовая запись', 'text':ALICE_ARTIFACTS,
                        'provider':'ElevenLabs', 'voice':'Alisa - Warm & Calm Storyteller', 'recording_ready':True},
    'linwen_statements': {'speaker': 'Линвэнь · реплика Кати', 'text': 'Что из этого можно проверить? Что мы пока знаем только со слов подозреваемых?'},
    'linwen_route': {'speaker': 'Линвэнь · реплика Кати', 'text': 'Можем ли мы установить, кто именно пронёс пакет через переход и кто встретился с посредником? У кого запросить наблюдение?'},
    'linwen_original': {'speaker': 'Линвэнь · реплика Кати', 'text': 'Оригинал восемьсот ноль четыре подтверждён.'},
})

MOON_LETTER = ('Повелитель Ветра, это ваш информатор. Торговая инспекция перехватила в духовной сети письмо '
                    'из лавки «Счастье с небес». Оно адресовано посреднику по партии номер двадцать четыре. '
                    'Внизу та же подпись, что и на квитанции Лань, — Фэн. Кто скрывается за этой подписью, я пока не знаю. '
                    'Знакомый из инспекции прислал мне копию письма. У грузовой службы я запросил копию накладной. '
                    'Обе бумаги в конверте со знаком убывающей луны. Вернитесь в покои, где котик, нарисованный '
                    'на тумбочке, охраняет ваши сны. На этот раз загляните за картину над ним. '
                    'Вместо слов в письме — пары цифр. Марианна, тут пригодится твой словарь духовной сети.')
LATE_SCENE_RECORDINGS = {
    'informant_fan_key_short': ('Информатор', MOON_LETTER),
    'informant_fan_key': ('Информатор', MOON_LETTER + ' Пока вы читаете письмо, я разыщу на складе дежурного, который принимал груз.'),
    'informant_keeper_intro': ('Информатор', KEEPER_INTRO),
    'warehouse_keeper': ('Кладовщик', KEEPER_STATEMENT),
    'informant_route_offer': ('Информатор', ROUTE_OFFER),
    'informant_archive_location': ('Информатор', OBSERVATION_REPLY),
    'informant_meeting_reply': ('Информатор', MEETING_REPLY),
    'informant_reveal': ('Се Лянь', REVEAL),
    'xie_lian_blessing': ('Се Лянь', XIE_LIAN_BLESSING),
}
LATE_ANSWER_RECORDINGS = {
    'late_' + key: (speaker, reply)
    for _, key, _, speaker, _, reply in QUESTIONS if speaker != 'Алиса'
}
for key, (speaker, text) in {**LATE_SCENE_RECORDINGS, **LATE_ANSWER_RECORDINGS}.items():
    SPEECH[key] = {'speaker': speaker, 'text': text, 'provider': 'ElevenLabs', 'recording_ready': True,
                   'voice': 'Maxim - Calm & Neutral' if speaker == 'Кладовщик' else 'Ivan - Warm Russian Conversational'}

SPEECH_TITLES = {'alice_intro':'Личное обращение', 'herald_opening':'Пропажа и приглашение помочь',
                'alice_help':'Помощь и открытие свёртков', 'alice_world':'Три мира и роли',
                'alice_artifacts':'Что у каждой в конверте и зачем нужны артефакты', 'alice_case':'Запрос архивной записи',
                'chancellery_reply':'Ответ канцелярии и поиск посылки 2.1'}


def final_letter(root):
    document = json.loads((root / 'app/assets/handouts/text.json').read_text())['message10']
    return document.split('\n', 1)[1].strip()


def build_scenes(catalog, progress, content, station=False):
    def speech(key):
        return {'id': key, 'kind': 'speech', **SPEECH[key], 'title':SPEECH_TITLES.get(key,SPEECH[key]['speaker']),
                'url': '/api/rehearsal/speech/' + key if SPEECH[key].get('recording_ready',True) else None}

    def clip(key):
        value = content.clips[key]
        speaker = value['role']
        if key in {'A04','A07','A08','A13','A20'}:
            speaker = 'Неизвестный информатор'
        if key == 'A04' and value['text'] != FIRST_CONTACT:
            return {'id':key,'kind':'cue','speaker':speaker+' · новая запись в TODO',
                    'text':FIRST_CONTACT,'recording_ready':False}
        return {'id': key, 'kind': 'clip', 'speaker': speaker, 'text': value['text'], 'url': '/api/audio/' + key}

    def wait(e):
        beat = {'id': 'wait:' + e['id'], 'kind': 'wait', 'event': e['id'], 'text': e.get('game_label',e.get('display_label',e['label'])), 'speaker': 'Действие участниц'}
        if e.get('display_label'):
            beat['display_label'] = e.get('game_label',e['display_label'])
        return beat

    scenes = {}
    for step in catalog['steps']:
        key = step['id']
        beats = [{'id': key + ':setting', 'kind': 'cue', 'speaker': 'Обстановка', 'text': step['setting']}]
        if key == 'arrival':
            beats += [speech('alice_intro'), speech('herald_opening'),
                      {'id':'katya:deliver_kits', 'kind':'cue', 'speaker':'Катя · действие в комнате',
                       'text':'Катя идёт за четырьмя свёртками, приносит их и раздаёт Софи, Марианне и Элизе наборы с их именами. Свой набор Линвэнь оставляет у себя.'}]
        elif key == 'cooking':
            intro=speech('alice_cooking_intro')
            if not intro['recording_ready']:
                intro.update({'kind':'cue','speaker':'Алиса · озвучка TODO'})
                intro.pop('url',None)
            beats.append(intro)
        elif key in {'find3', 'find4'}:
            message=speech('informant_complaint_parcel' if key == 'find3' else 'informant_terrace_gift')
            if not message['recording_ready']:
                message.update({'kind':'cue','speaker':'Информатор · озвучка TODO'})
                message.pop('url',None)
            beats.append(message)
        elif key == 'reveal' and 'accusation' in progress.get('done', []):
            beats.append(speech('informant_reveal'))
        elif key == 'find6':
            known = 'index' in progress['opened'] or {'A18', 'A20'}.intersection(progress['listened'])
            beats.append(speech('informant_fan_key_short' if known else 'informant_fan_key'))
        elif key == 'craftsman':
            beats.append(speech('informant_route_offer'))
        elif key == 'blessing':
            message=speech('xie_lian_blessing')
            if not message['recording_ready']:
                message.update({'kind':'cue','speaker':message['speaker']+' · озвучка TODO'})
                message.pop('url',None)
            beats.append(message)
        elif step['clip']:
            if step['clip'] == 'A20' and 'A20' in progress['listened']:
                beats.append({'id': 'A20:already', 'kind': 'cue', 'speaker': 'Уже произошло · повторно не включаем', 'text': 'А20 уже звучала. Материалы остаются у группы. Ранее информатор сказал:\n' + content.clips['A20']['text']})
            else:
                beats.append(clip(step['clip']))
        if key == 'find8' and 'index' in progress.get('done', []) and 'find8' not in progress['done']:
            beats.append({'id':'informant:archive_reminder','kind':'cue','speaker':'Послание информатора', 'text':OBSERVATION_REPLY})
        if key == 'cooking':
            beats.append({'id':'participants:cooking','kind':'cue',
                          'speaker':'Софи, Катя, Марианна и Элиза · действие в комнате','text':COOKING_ACTION})
        if key == 'find3':
            beats.append({'id':'participants:open_gift_parcel','kind':'cue',
                          'speaker':'Софи, Катя, Марианна и Элиза · действие в комнате','text':PARCEL_ACTION})
        if key == 'fraud':
            text=complaint_study_text(progress['opened'])
            if 'complaint' not in progress['opened']:
                beats[0]['text']='Для разбора нужна жалоба из посылки со свадебным даром Софи. Она ещё не получена.'
            beats.append({'id':'participants:study_complaint','kind':'cue','speaker':'Участницы · чтение документов','text':text})
        if key == 'theft':
            beats.append(speech('alice_case'))
            beats.append({'id':'katya:archive_request', 'kind':'cue', 'speaker':'Катя · реплика участницы', 'text':'Алиса, попроси Небесную канцелярию выдать архивную запись о благословении Софи.'})
        if key == 'find1':
            beats.append({'id':'participants:study_papers','kind':'cue','speaker':'Участницы · изучение находки','text':STUDY_CUE})
            beats.append({'id':'alice:free_contact','kind':'cue','speaker':'Алиса · письменная подсказка','text':CONTACT_CUE})
        if key == 'find1' and 'find1' in progress.get('done', []):
            held=set(progress['opened'])
            if not {'false_pass','archive_pass'} <= held:
                comparison='Для сравнения нужны предъявленный пропуск и официальный образец. Оба лежат в конверте информатора вместе с корешком. Проверьте содержимое найденного конверта.'
            elif 'seals' in progress['done']:
                comparison='Оба пропуска уже получены, сравнение выполнено. Сохранённый результат приведён ниже; повторять действие не требуется.'
            else:
                comparison='Положите предъявленный пропуск и официальный образец рядом. Сравните зону допуска, условия выноса и оттиск с контрольным образцом Линвэнь. Обсудите различия и только затем отметьте «Сравнили пропуска и оттиски».'
            beats.append({'id':'participants:compare_passes','kind':'cue','speaker':'Участницы · дополнительная проверка','text':comparison})
        if key == 'find2':
            beats.append(speech('informant_butterfly'))
        if key == progress.get('step') and key in ('index', 'warehouse'):
            document = 'index' if key == 'index' else 'message10'
            if document not in progress['opened'] and parcel_hints.available(document, progress):
                beats.append(parcel_hints.clue_turn(document, station))
        for e in step['actions']:
            beats.append(wait(e))
            if station and key == progress.get('step') == 'warehouse' and e['id'] == 'message10':
                beats.append({'id': 'alice_final_letter', 'speaker': 'Алиса', 'title': 'Письмо Се Ляня',
                              'kind': 'speech', 'url': '/skill/alice_final_letter', 'recording_ready': True,
                              'text': final_letter(content.root) if 'message10' in progress['opened'] else ''})
            if key == 'index' and e['id'] == 'index':
                beats.append(speech('informant_archive_location'))
            if key == 'find8' and e['id'] == 'request_meeting':
                beats.append(speech('informant_meeting_reply'))
                if key == progress.get('step') and 'meeting' not in progress['opened']:
                    # The player takes a snapshot before the group confirms the sealed request.
                    # Keep its place in that sequence; the skill checks eligibility at playback.
                    clue = parcel_hints.clue_turn('meeting', station)
                    if not parcel_hints.available('meeting', progress):
                        clue['text'] = ''
                    beats.append(clue)
            if key == 'find8' and e['id'] == 'find8':
                beats.append({'id':'participants:request_file','kind':'cue','speaker':'Участницы · работа с уликами',
                              'text':'Где прекращается наблюдение агента? Сверьте номер его последней встречи с индексом. Чтобы узнать, что произошло внутри, укажите встречу в бланке и заверьте запрос оттиском «Запрос».'})
            if key == 'find2' and e['id'] == 'find2':
                beats.append({'id':'host:wait_eliza_inspection','kind':'cue','speaker':'Для ведущей · без озвучки',
                              'text':'Конверт найден. Ждём, пока Элиза сама поймёт, что бабочку нужно исследовать: осмотрит предмет и бирку, вспомнит инструкцию эксперта и осветит оборот амулетом духовного света. Элиза должна обнаружить на обороте скрытую метку «17». Пока участницы только фиксируют число; его значение выяснится позже по реестру мастерской. Не озвучиваем ей следующий ход и не называем скрытую метку заранее. Кнопку «Осветили бабочку амулетом» нажимаем только после реального осмотра.'})
            if key == 'theft' and e['id'] == 'archive_request':
                beats.append({'id':'pause:chancellery_reply', 'kind':'pause', 'duration_ms':3000,
                              'speaker':'Автоматическая пауза', 'text':'Пауза 3 секунды перед ответом Дежурного Небесной канцелярии.'})
                reply = speech('chancellery_reply')
                if not SPEECH['chancellery_reply'].get('recording_ready', True):
                    reply.update({'kind':'cue', 'speaker':SPEECH['chancellery_reply']['speaker']+' · озвучка в TODO',
                                  'title':'Ответ канцелярии · текст, запись в TODO'})
                    reply.pop('url', None)
                beats.append(reply)
                beats.append({'id':'participants:archive_parcel', 'kind':'cue', 'speaker':'Участницы · действие в комнате',
                              'text':'По подсказке канцелярии участницы находят '+game_package_label('2.1')+' и открывают её.'})
            if key == 'arrival' and e['id'] == 'kits':
                beats.append(speech('alice_help'))
                beats.append({'id':'participants:unwrap', 'kind':'cue', 'speaker':'Участницы · действие в комнате',
                              'text':'Участницы открывают свёртки и конверты с личными материалами, рассматривают карточки. Алиса объясняет мир и инструменты.'})
                beats.append({'id':'pause:unwrap', 'kind':'pause', 'duration_ms':8000, 'speaker':'Автоматическая пауза',
                              'text':'Пауза 8 секунд: участницы разворачивают свёртки и достают личные материалы.'})
                beats.append(speech('alice_world'))
                beats.append({'id':'pause:artifacts', 'kind':'pause', 'duration_ms':3000, 'speaker':'Автоматическая пауза',
                              'text':'Пауза 3 секунды перед знакомством с предметами.'})
                beats.append(speech('alice_artifacts'))
            if key == 'original' and e['id'] == 'return_signed':
                beats.append(clip('A24'))
            if key == 'original' and e['id'] == 'verify_original':
                beats.append(speech('linwen_original'))
        if key == 'find7':
            beats.extend([speech('informant_keeper_intro'), speech('warehouse_keeper')])
        scenes[key] = beats
    return scenes
