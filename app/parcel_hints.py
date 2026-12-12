"""Подсказки Алисы к физическим конвертам после появления следа."""
import re

from .packages import HINT_PACKETS
from .request_availability import request_available
from .contact_availability import contact_known, named_later_contact


REQUEST_DOCUMENTS = ('check_pei', 'check_hua', 'check_qi', 'expertise')
DOSSIERS = ('he', 'qi')
FIND_EVENTS = {'find_' + doc: doc for doc in (*REQUEST_DOCUMENTS, *DOSSIERS)}


def available(document, progress):
    if progress['step'] == 'arrival':
        return False
    done = progress['done']
    if document == 'index':
        return progress['step'] == 'index' and 'read_moon_documents' in done and 'request_route' in done
    if document == 'meeting':
        return progress['step'] == 'find8' and 'request_meeting' in done
    if document == 'message10':
        return progress['step'] == 'warehouse' and 'name_revealed' in done
    if document == 'check_he':
        return 'request:he_check' in done and request_available({'id': document}, progress)
    if document == 'hua':
        return 'find2' in progress['done']
    if document in DOSSIERS:
        return contact_known(document, progress)
    return request_available({'id': document}, progress)


def requested_document(query):
    if 'проверк' in query or re.search(r'\bпровер(?:ь|ить|ьте|им)\b', query):
        if any(word in query for word in ('показан', 'слов', 'алиби', 'проверк')):
            if re.search(r'\bп[эе][йи]?\s*(?:мин|вин)[а-я]*\b', query):
                return 'check_pei'
            if re.search(r'\bхуа\s*ч[эе]н', query):
                return 'check_hua'
            later = named_later_contact(query)
            if later:
                return 'check_' + later
    if ('экспертиз' in query or 'заключение эксперт' in query or
            ('бабоч' in query and any(word in query for word in ('исследу', 'исследова', 'проверь', 'проверить')))):
        if not query.startswith(('зачем ', 'почему ', 'что значит ', 'что такое ')):
            return 'expertise'
    if 'досье' in query and re.search(r'\bхуа\s*ч[эе]н', query):
        return 'hua'
    if any(word in query for word in ('досье', 'кто такой', 'расскажи о')):
        return named_later_contact(query)
    return None


def clue_turn(document, station):
    key = 'alice_parcel_' + document
    return {'id': key, 'speech': key, 'speaker': 'Алиса',
            'text': HINT_PACKETS[document]['alice_hint'],
            'kind': 'speech' if station else 'cue',
            'url': '/skill/' + key if station else None}
