"""Иллюстрированная комплектация для ведущей, независимо от игрового прогресса."""
import json
from pathlib import Path

from .rehearsal_data import CATALOG, TOP, BOTTOM
from .printed_materials import CARD_IDS, PRINTED_FILES, FINAL_PAGES, FINAL_PDF, printed_image, printed_pdf


PDF_SOURCES = {
    'final_letter':('Послание Се Ляня · отдельный лист','final_letter.pdf'),
    'spiritual_intercept':('Перехват духовной сети · отдельный лист','spiritual_intercept.pdf'),
    'courier_waybill':('Курьерская накладная · отдельный лист','courier_waybill.pdf'),
    'he_receipt':('Ресторанный счёт Хэ Сюаня · отдельный лист','he_restaurant_receipt.pdf'),
    'workshop_celestial':('Реестр мастерской · отдельный лист','workshop_celestial.pdf'),
    'handouts':('Раздатка 6.3','quest_sofia_v6_3_handouts.pdf'),
    'cards':('Карточки персонажей 6.3','sofia_character_cards_v6_3_individual.pdf'),
    'advertising_tag':('Рекламная бирка «Счастье с небес» · отдельный лист','advertising_tag.pdf'),
}
PREPARATION_ARTIFACTS = {'control_stamps':'control_stamps.webp','courier_sample':'courier_sample.webp'}

# Only these physical batches belong inside numbered parcels. Other batches
# triggered by the same game event remain in the organizer's folder.
PACKET_BATCHES = {
    '2.1':[('Внутри','case',0)],
    '2.2':[('Внутри','find_pei',0)],
    '3.1':[('Внутри','find1',0)],
    '3.3':[('Внутри','find2',0)],
    '4.1':[('Внутри','find3',0)],
    '5.1':[('Внутри подарочной упаковки','find4',0)],
    '5.2':[('Внутри запечатанного конверта','find_trade_documents',0)],
    '6.2':[('Внутри запечатанного конверта','open_moon_envelope',0)],
    '6.3':[('Внутри','find8',0)],
    '6.4':[('Внутри','open_meeting_file',0)],
    '8.1':[('Снаружи закрытой коробки','find10',0),('Внутри закрытой коробки','open_final',0)],
}

PREPARATION_ENVELOPES = {
    '2.3':['check_pei'], '3.4':['workshop'], '3.5':['hua'], '3.6':['he'],
    '3.7':['he_receipt','check_he'], '3.8':['check_hua'], '3.9':['expertise'],
    '6.5':['index','archive_request'], '6.6':['qi'], '6.7':['check_qi'], '8.2':['message10'],
}

ASSEMBLY_NOTES = {
    '1.1':'Правила: один личный экземпляр. Всего напечатать четыре экземпляра правил.',
    '1.2':'Три готовых оттиска взять с отдельного печатного листа 1.07. Официальный бланк № 27 лежит в конверте 3.1.',
    '1.3':'Словарь закрепить снаружи чехла веера.',
    '3.1':'Вложить только предъявленный пропуск, официальный образец и корешок. Лист 2.05 не вкладывать: подсказка уже звучит в записи A04.',
    '3.3':'Рекламная карточка и полоска торговой инспекции — на отдельном печатном листе 3.01. Положить их рядом с бабочкой. Скрытую метку «17» нанести УФ-маркером на оборот самой бабочки; на рекламе её нет.',
    '4.1':'Внутри только раскраска и жалоба с квитанцией в отдельном запечатанном кармане. Новое сообщение передаётся через духовную сеть; бумажный макет послания 3 не печатать и не вкладывать. Досье Хэ Сюаня (3.6) лежит под подносом в комнате, где комод с котиком. Досье Ци Жуна (6.6) лежит между шкафом и зеркалом в комнате, где кровать с зелёным покрывалом. Каждое открывают по запросу, когда появляется соответствующий след.',
    '8.1':'Наружные документы доступны при нахождении коробки. Благословение и карточка финального свитка остаются внутри до разрешения на открытие. Аксессуары упаковать отдельно внутри коробки.',
}


class Preparation:
    def __init__(self, root):
        self.root = Path(root)

    def image_path(self, key):
        doc = CATALOG['documents'].get(key)
        if not doc:
            raise ValueError('Неизвестный документ подготовки')
        if key in PRINTED_FILES or key in CARD_IDS:
            return printed_image(self.root, key)
        if key == 'archive_pass':
            return self.artifact_path('courier_sample')
        return self.root/'app/assets/handouts'/doc['image']

    def artifact_path(self, key):
        if key not in PREPARATION_ARTIFACTS:
            raise ValueError('Неизвестное изображение подготовки')
        if key == 'control_stamps':
            return printed_image(self.root, key)
        return self.root/'app/assets/preparation'/PREPARATION_ARTIFACTS[key]

    def pdf_path(self, key):
        if key == 'print_final':
            return self.root/FINAL_PDF
        if key.startswith('print_'):
            return printed_pdf(self.root, key.removeprefix('print_'))
        if key not in PDF_SOURCES:
            raise ValueError('Неизвестный источник подготовки')
        source = self.root/'materials/current'/PDF_SOURCES[key][1]
        return source if source.is_file() else self.root/FINAL_PDF

    def document(self, key):
        doc = CATALOG['documents'][key]
        if key in PRINTED_FILES or key in CARD_IDS:
            page = FINAL_PAGES[key]
            part = ('Лицевая сторона карточки' if key.startswith('card_') else
                    'Оборот карточки' if key.startswith('role_') else
                    'Лист или часть листа итогового комплекта')
            return {'id':key, 'title':doc['title'], 'source':'printed',
                    'source_title':'Итоговый комплект 11 декабря 2026', 'page':page, 'part':part,
                    'image_url':'/api/preparation/handout/'+key,
                    'pdf_url':f'/api/preparation/pdf/print_final#page={page}', 'note':''}
        if doc['source'] == 'cards':
            part = 'Лицевая сторона карточки' if key.startswith('card_') else 'Оборот той же карточки'
        else:
            part = ('Весь лист' if doc['box'] is None else 'Верхняя половина' if doc['box'] == TOP
                    else 'Нижняя половина' if doc['box'] == BOTTOM else 'Левая часть' if key == 'stub'
                    else 'Правая часть' if key == 'receiver' else 'Фрагмент листа')
        return {'id':key, 'title':doc['title'], 'source':doc['source'], 'source_title':PDF_SOURCES[doc['source']][0],
                'page':doc['page'], 'part':'Бланк без полоски оттисков' if key == 'archive_pass' else part,
                'image_url':'/api/preparation/artifact/courier_sample' if key == 'archive_pass' else '/api/preparation/handout/'+key,
                'pdf_url':f"/api/preparation/pdf/{doc['source']}#page={doc['page']}",
                'note':'Официальный бланк вложить в 3.1; три оттиска отдельно вложить в 1.2.' if key == 'archive_pass' else ''}

    def _group(self, title, documents, items=(), recipient='', place=''):
        return {'title':title, 'documents':list(documents),
                'items':[{'id':key,'title':CATALOG['items'][key]['title']} for key in items],
                'recipient':recipient, 'place':place, 'artifacts':[]}

    def data(self):
        source = json.loads((self.root/'materials/house/packages.json').read_text())
        participants = {p['package_number']:p for p in CATALOG['participants']}
        packets = []
        assigned = set()
        for packet in source['packages']:
            number = packet['label']
            if number in participants:
                person = participants[number]
                groups = [self._group('Личные бумаги и предметы',person['documents'],person['items'],person['name'])]
                if number == '1.2':
                    groups[0]['artifacts'] = ['control_stamps']
            elif number in PREPARATION_ENVELOPES:
                groups = [self._group('Внутри запечатанного конверта',PREPARATION_ENVELOPES[number],recipient='Вся группа')]
            else:
                groups = []
                for title,event,index in PACKET_BATCHES[number]:
                    batch = CATALOG['deliveries'][event][index]
                    groups.append(self._group(title,batch['documents'],batch['items'],batch['recipient'],batch['place']))
            assigned.update(doc for group in groups for doc in group['documents'])
            status = packet['status']
            if number == '1.2':
                status = 'Правила: по одному экземпляру в каждый начальный свёрток. Три готовых оттиска — с отдельного печатного листа 1.07. Официальный образец — в конверте 3.1.'
            packets.append({**packet,'status':status,'groups':groups,'assembly_note':ASSEMBLY_NOTES.get(number,'')})

        extras = []
        separate = {doc for group in extras for doc in group['documents']}
        remaining = [key for key in CATALOG['documents'] if key not in assigned | separate | {'preorder','ledger','workshop','message1'}]
        if remaining:
            extras.append(self._group('Остальные бумаги ведущей',remaining))
        request_copies=[]
        return {'title':'Все свёртки · подготовка', 'packages':packets, 'separate_deliveries':extras,'request_copies':request_copies,
                'documents':{key:self.document(key) for key in CATALOG['documents'] if key != 'message1'},
                'artifacts':{'control_stamps':{'id':'control_stamps','title':'Три бумажных оттиска',
                                              'source':'printed','source_title':'Итоговый комплект 11 декабря 2026','page':34,
                                              'part':'Отдельный лист 1.07 · три готовых оттиска',
                                              'image_url':'/api/preparation/artifact/control_stamps',
                                              'pdf_url':'/api/preparation/pdf/print_final#page=34','note':''}},
                'sources':[{'id':'final_print','title':'Итоговый комплект · 39 страниц',
                            'url':'/api/preparation/pdf/print_final'}]}
