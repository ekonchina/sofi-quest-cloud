"""Вопросы для проверки шага изучения; показ списка ничего не отправляет."""
from .contacts import SAMPLE_FORWARD, SAMPLE_REPLY
from .document_answers import document_answer
from .complaint_parcel import TRADE_QUESTION
from .scenes import SPEECH


def complaint_questions(progress):
    held=set(progress['opened'])
    if 'complaint' not in held:return []
    items=[('complaint_facts','Информатор, что подтверждает жалоба Лань?')]
    if {'tag','preorder'} & held:
        items.append(('complaint_ad','Информатор, как жалоба связана с рекламой лавки?'))
    if 'passport' in held:
        items.append(('complaint_link','Информатор, свиток из жалобы — это свиток Софи или другой?'))
    items.append(('feng','Информатор, кто такой Фэн?'))
    items.append(('feng_interview','Информатор, можно опросить Фэна?'))
    if 'ledger' in held:
        items.append(('trade_findings','Информатор, что торговая книга добавляет к жалобе?'))
    if not {'ledger','preorder'} <= held:
        items.append(('trade_documents',TRADE_QUESTION))
    questions=[]
    for key,question in items:
        item={'id':key,'question':question,'recipient':'Информатор · через духовную сеть',
              'status':'todo','status_label':'Ответ подготовлен · озвучка TODO'}
        history=progress.get('chat',[])
        asked=any(m['role']=='user' and m['text']==question for m in history)
        if 'asked:'+key in progress.get('optional_hints',[]) or asked:
            reply=document_answer(question,held)
            if reply:item['answer_text']=reply['text']
        questions.append(item)
    return questions


def study_questions(progress):
    if progress['step']=='fraud':return complaint_questions(progress)
    if progress['step'] != 'find1' or 'find1' not in progress['done']:
        return []
    held = set(progress['opened'])
    hints = set(progress.get('optional_hints', []))
    questions = []

    def add(key, question, recipient, status='todo', label='Ответ по документам · реплика TODO'):
        if 'asked:'+key in hints:
            label='Вопрос уже задан · реплика TODO'
        questions.append({'id': key, 'question': question, 'recipient': recipient,
                          'status': status, 'status_label': label})

    official = 'Небесная канцелярия · через Алису'
    informant = 'Информатор · через духовную сеть'
    if {'rules', 'incident', 'false_pass', 'stub'} <= held:
        add('identity', 'Почему посетителя пропустили, если его имя и лицо не зарегистрированы?', official)
        add('pass_rights', 'Какие права давал пропуск № 27 и почему по нему выпустили пакет?', official)
    if {'rules', 'stub'} <= held:
        add('ticket', 'Информатор, что это за корешок?', informant)
        if 'asked:ticket' in hints or 'receiver' in held:
            add('recipient', 'Информатор, где искать вторую часть грузового талона № 94?', informant)
    if {'rules', 'stub', 'passport'} <= held:
        add('package', 'Информатор, 180 граммов и красная нить совпадают с описанием свитка?', informant)
    if 'false_pass' in held:
        received = 'archive_pass' in held
        requested = 'request:archive_sample' in progress['done']
        add('sample', 'Как сравнить найденный пропуск с официальным образцом?' if received
            else 'Нужен официальный образец пропуска № 27', official,
            'received' if received else 'todo',
            'Образец получен · можно сравнить' if received else
            'Запрос отправлен · найдите конверт' if requested else
            'Запрос и поиск конверта · ответ дежурного записан' if SPEECH['chancellery_sample_reply'].get('recording_ready')
            else 'Запрос и поиск конверта · реплики TODO')
    if 'incident' in held:
        heard = 'A10' in progress.get('listened', [])
        add('pei', 'Повтори сообщение Пэй Мина' if heard else 'Хотим расспросить Пэй Мина',
            'Пэй Мин · Алиса передаёт обращение', 'recording',
            'Готовая запись · можно повторить' if heard else 'Готовая запись Пэй Мина')
        if 'pei' not in held:
            add('dossier', 'Кто такой Пэй Мин?', 'Алиса · поиск отдельного досье', 'recording',
                'Готовая реплика Алисы · затем поиск досье')
    if 'message1' in held:
        add('traders', 'Информатор, что известно о торговцах Призрачного города и связи с нашим делом?', informant)
    history=progress.get('chat', [])
    for question in questions:
        asked='asked:'+question['id'] in hints
        positions=[i for i, message in enumerate(history)
                   if message['role']=='user' and message['text']==question['question']]
        if asked or positions:
            canonical=document_answer(question['question'],held)
            if canonical:
                question['answer_text']=canonical['text']
                question['status_label']='Ответ подготовлен · озвучка TODO'
            elif positions:
                answers=[]
                for message in history[positions[-1]+1:]:
                    if message['role']=='user':break
                    if message['role']=='assistant':answers.append(message['text'])
                if answers:question['answer_text']='\n\n'.join(answers)
        if question['id']=='sample' and 'request:archive_sample' in progress['done'] and 'archive_pass' not in held:
            question['answer_text']='Алиса: '+SAMPLE_FORWARD+'\n\nДежурный Небесной канцелярии: '+SAMPLE_REPLY
            if SPEECH['chancellery_sample_reply'].get('recording_ready'):
                question['status']='recording'
    return questions
