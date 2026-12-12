"""Обращения к записанному собеседнику и два голоса архивного запроса."""
import re
from .content import normalize

PEI_CONTACT = 'Свяжусь с Пэй Мином и передам ваши вопросы.'
PEI_RECORDED_ONLY = ('Пэй Мин передал записанное сообщение. Других ответов от него пока нет. '
                     'Его слова можно проверить по документам.')
SAMPLE_FORWARD = 'Передаю запрос в Небесную канцелярию.'
SAMPLE_REPLY = ('Линвэнь, ваш запрос принят. Официальный образец курьерского пропуска номер двадцать семь подготовлен. '
                'Запечатанный конверт уже доставлен в ваш дом. Ищите под краем ковра в большой комнате.')
CONTACT_CUE = 'Можно обратиться к собеседнику или задать Алисе вопрос своими словами.'


def pei_contact_intent(text,history,heard):
    query=normalize(text)
    named=bool(re.search(r'\bп[эе][йи]?\s*(?:мин|вин)[а-я]*\b',query))
    if named and any(word in query for word in ['повтори','повторить','еще раз','включи сообщение','включи запись']):return 'repeat'
    if named and re.search(r'\bд?опрос(?:ить|и|ите|им)\b', query):
        return 'call'
    if named and any(word in query for word in ['расспрос','свяж','позов','вызов','поговор','связать','связаться']):return 'call'
    if any(word in query for word in ['проверь','проверить','проверим','проверк','показан','алиби','досье','кто такой','расскажи о']):return None
    addressed=bool(re.match(r'\s*п[эе][йи]?\s*мин[а-я]*\s*[,!:]',text.lower()))
    if heard and named and (addressed or re.match(r'^п[эе][йи]?\s*мин[а-я]*\s+(почему|зачем|где|когда|ты|что)\b',query)):return 'followup'
    if heard and history and history[-1].get('speaker')=='Пэй Мин' and re.search(r'\b(ты|тебя|тебе|твой)\b',query):return 'followup'
    return None


def vague_document_question(text):
    query=normalize(text)
    if any(word in query for word in ['пропуск','талон','корешок','журнал','справк','27','94']):return False
    return any(word in query for word in ['что означает','что значит','что это за','что за бумага','что за документ']) and any(word in query for word in ['бумаг','документ','это'])
