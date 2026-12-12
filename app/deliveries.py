"""Кто получает что: игровые бумаги отдельно от физического содержимого."""
from .packages import HINT_PACKETS, package_label, game_package_label

ITEMS = {
    'red_robe': {'title':'Красный халат для Софи', 'kind':'fabric'},
    'veil': {'title':'Красное покрывало хунгайтоу · по желанию', 'kind':'fabric'},
    'black_robe': {'title':'Чёрный халат Линвэнь', 'kind':'fabric'},
    'light_robe': {'title':'Белый или светлый халат', 'kind':'fabric'},
    'green_outfit': {'title':'Зелёный закрытый наряд', 'kind':'fabric'},
    'red_thread': {'title':'Красная нить с двумя узлами', 'kind':'thread'},
    'stamps': {'title':'Три готовых бумажных оттиска · без штампа и подушечки', 'kind':'stamp'},
    'folder': {'title':'Папка организатора', 'kind':'folder'},
    'fan': {'title':'Веер в чехле', 'kind':'fan'},
    'uv_light': {'title':'Амулет · УФ-фонарик', 'kind':'light'},
    'bookmark': {'title':'Тематическая закладка · необязательно', 'kind':'bookmark'},
    'butterfly': {'title':'Серебристая бабочка · оборот осматривают амулетом', 'kind':'butterfly'},
    'butterfly17': {'title':'На обороте проявилась УФ-метка 17', 'kind':'butterfly17'},
    'mosaic': {'title':'Подарок · раскраска по «Благословению небожителей»', 'kind':'coloring_book'},
    'linen': {'title':'Книга — свадебный подарок Софи', 'kind':'wrapped'},
    'paired_thread': {'title':'Парная красная нить на свитке', 'kind':'thread'},
    'accessories_closed': {'title':'Упакованные аксессуары · открыть после поздравления', 'kind':'wrapped'},
    'accessories': {'title':'Праздничные аксессуары девичника', 'kind':'accessories'},
}

PARTICIPANTS = [
    {'id':'sofi', 'name':'Софи', 'role':'Прекрасная невеста', 'portrait':'card_sofi', 'role_document':'role_sofi',
     'documents':['card_sofi','role_sofi','memo_sofi','rules','worksheet'], 'items':['red_thread'],
     'why':'Софи — невеста и получательница свадебного благословения. Для неё приготовили образец нити, парный той, что прикреплена к свитку. Позже она сравнит узлы и вместе с подругами проверит находку по архивной выписке.',
     'sealed':[], 'sealed_label':'У Софи карточка, памятка и красная нить. Архивная выписка о свитке появится у группы по запросу Кати.',
     'use':'Сверяет свою нить с образцами и подтверждает право на оригинал.', 'preparation':''},
    {'id':'katya', 'name':'Катя', 'role':'Линвэнь · Небесная канцелярия', 'portrait':'card_katya', 'role_document':'role_katya',
     'documents':['card_katya','role_katya','memo_katya','linwen_pass','rules'], 'items':['stamps','folder'],
     'why':'Линвэнь ведает архивом, поэтому Кате доверены архивные сведения и право запрашивать выписки. Оттиски помогают сверять печать и заверять запросы и возврат.',
     'sealed':[], 'sealed_label':'Служебный пропуск Линвэнь: открыть сразу. Курьерский образец № 27 находится в конверте 3.1 вместе с предъявленным пропуском и корешком.',
     'use':'Сверяет оттиски, выдаёт сведения, заверяет запрос и акт возврата. Не решает дело за группу.',
     'correction':'Три бумажных оттиска: образец для сравнения печати, заверение запроса и оформление возврата.',
     'preparation':'Три оттиска напечатаны на странице 34 итогового PDF. Один для сравнения, два для запроса и акта возврата.'},
    {'id':'marianna', 'name':'Марианна', 'role':'Ши Цинсюань · Повелитель Ветра', 'portrait':'card_marianna', 'role_document':'role_marianna',
     'documents':['card_marianna','role_marianna','memo_marianna','dictionary','rules'], 'items':['fan'],
     'why':'Повелитель Ветра помогает с посланиями между мирами. Поэтому у Марианны веер со словарём духовной сети, который пригодится для расшифровки.',
     'sealed':[], 'sealed_label':'Конверт со словарём закреплён снаружи чехла веера. Открыть при знакомстве с набором.',
     'use':'Расшифровывает перехваченные сообщения с помощью словаря.',
     'preparation':'Закрепить словарь снаружи чехла веера.'},
    {'id':'eliza', 'name':'Элиза', 'role':'Юйши Хуан · Повелительница Дождя', 'portrait':'card_eliza', 'role_document':'role_eliza',
     'documents':['card_eliza','role_eliza','memo_eliza','expert_guide','rules'], 'items':['uv_light'],
     'why':'Элизе поручена проверка предметов и следов. Поэтому ей переданы инструкция эксперта и амулет духовного света для поиска скрытых меток.',
     'sealed':[], 'sealed_label':'Инструкция эксперта: открыть и прочитать при знакомстве с набором.',
     'use':'Осматривает находки, фиксирует скрытые метки и запрашивает экспертизу.', 'preparation':''},
]
for person, number in zip(PARTICIPANTS, ['1.1','1.2','1.3','1.4']):
    person['package_number'] = number
    person['package_label'] = package_label(number)


def delivery(title, recipient, documents=(), items=(), place='Внутри'):
    return {'title':title, 'recipient':recipient, 'documents':list(documents), 'items':list(items), 'place':place}


DELIVERIES = {
    'case': [delivery(package_label('2.1'), 'Вся группа', ['passport','incident'], place='Внутри найденного запечатанного свёртка')],
    'find_pei':[delivery(package_label('2.2'),'Вся группа',['pei'],place='Внутри найденного конверта с досье')],
    'find1':[delivery(package_label('3.1'),'Софи, затем вся группа',['false_pass','archive_pass','stub'],['bookmark'])],
    'find2':[delivery(package_label('3.3'),'Софи и Элиза',['tag'],['butterfly'],place='За подушками рыжего дивана в большой комнате; отдельный запечатанный свёрток')],
    'find_hua_dossier':[delivery(package_label('3.5'),'Вся группа',['hua'],place=HINT_PACKETS['hua']['place'])],
    'find_he':[delivery(package_label('3.6'),'Вся группа',['he'],place=HINT_PACKETS['he']['place'])],
    'find_qi':[delivery(package_label('6.6'),'Вся группа',['qi'],place=HINT_PACKETS['qi']['place'])],
    'find_check_pei':[delivery(package_label('2.3'),'Вся группа',['check_pei'],place=HINT_PACKETS['check_pei']['place'])],
    'find_check_hua':[delivery(package_label('3.8'),'Вся группа',['check_hua'],place=HINT_PACKETS['check_hua']['place'])],
    'find_check_qi':[delivery(package_label('6.7'),'Вся группа',['check_qi'],place=HINT_PACKETS['check_qi']['place'])],
    'find_expertise':[delivery(package_label('3.9'),'Элиза → вся группа',['expertise'],place=HINT_PACKETS['expertise']['place'])],
    'uv':[delivery('Результат осмотра амулетом','Элиза → вся группа',items=['butterfly17'],place='На обороте предмета')],
    'find3':[delivery('Подарочная посылка № 3','Софи → вся группа',['complaint'],['mosaic'],place='Раскраска внутри; жалоба с квитанцией в отдельном запечатанном кармане')],
    'find4':[delivery('Подарок № 4','Софи',items=['linen'])],
    'find_trade_documents':[delivery(package_label('5.2'),'Вся группа',['ledger','preorder'],place='В запечатанном конверте за картиной в большой комнате')],
    'open_moon_envelope':[delivery(package_label('6.2'),'Марианна и вся группа',['intercept','waybill'])],
    'index':[{**delivery('Индекс наблюдений','Вся группа',['index'],place=HINT_PACKETS['index']['place']),'game_title':'Конверт 6.5 (индекс и бланк запроса)'}, delivery('Бланк запроса','Катя · Линвэнь',['archive_request'],place='В конверте 6.5 для заверения оттиском')],
    'find8':[delivery(package_label('6.3'),'Вся группа',['post','crossing','agent'])],
    'open_meeting_file':[delivery(package_label('6.4'),'Вся группа',['meeting','identification','receiver'],place=HINT_PACKETS['meeting']['place'])],
    'message10':[{**delivery('Послание Се Ляня','Софи и вся группа',['message10'],place=HINT_PACKETS['message10']['place']),'game_title':'Конверт 8.2 (письмо Софи)'}],
    'find10':[delivery('Финальная коробка · наружные документы','Софи сверяет; Катя оформляет',['inventory','threads','return_act'],place='Прикреплено снаружи закрытой коробки')],
    'open_final':[delivery('Открытая коробка','Софи',['blessing','outer_card'],['paired_thread','accessories_closed'])],
    'celebrated':[delivery('После поздравления Се Ляня','Вся группа',items=['accessories'],place='Достали из коробки и открыли')],
}

for event_id, number in {'find3':'4.1','find4':'5.1','open_moon_envelope':'6.2','find8':'6.3','open_meeting_file':'6.4','find10':'8.1','open_final':'8.1'}.items():
    DELIVERIES[event_id][0]['title'] = package_label(number)

for event_id, number in {'case':'2.1','find_pei':'2.2','find1':'3.1','find2':'3.3',
                         'find3':'4.1','find4':'5.1','open_moon_envelope':'6.2',
                         'find8':'6.3','open_meeting_file':'6.4','find10':'8.1','open_final':'8.1'}.items():
    DELIVERIES[event_id][0]['game_title']=game_package_label(number,contents=True)


def inventory(progress):
    opened = set(progress['opened'])
    done = set(progress['done'])
    people = []
    personal = set()
    gifts = {'find1':['bookmark'], 'find3':['mosaic'], 'find4':['linen'], 'open_final':['paired_thread']}
    for person in PARTICIPANTS:
        ids = person['documents'] + person['sealed']
        personal.update(ids)
        items = list(person['items']) if 'kits' in done else []
        if person['id']=='sofi':
            items += [item for event, values in gifts.items() if event in done for item in values]
        people.append({'id':person['id'], 'name':person['name'], 'role':person['role'], 'portrait':person['portrait'],
                       'documents':[d for d in ids if d in opened], 'items':items,
                       'sealed':[d for d in person['sealed'] if d not in opened] if 'kits' in done else [],
                       'received':'kits' in done})
    shared_items = ['butterfly17' if 'uv' in done else 'butterfly'] if 'find2' in done else []
    if 'celebrated' in done:
        shared_items += ['accessories']
    return {'participants':people, 'shared':{'documents':[d for d in progress['opened'] if d not in personal], 'items':shared_items}}
