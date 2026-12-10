"""Единые основания знакомства, запроса досье и прослушивания собеседника."""
import re

CONTACTS = {
    'hua': {'clip':'A09','name':'Хуа Чэн','source':'tag'},
    'pei': {'clip':'A10','name':'Пэй Мин','source':'incident'},
    'he': {'clip':'A11','name':'Хэ Сюань','source':'workshop'},
    'qi': {'clip':'A12','name':'Ци Жун','source':'identification'},
}


def contact_known(key,progress):
    meta=CONTACTS[key]
    return (key in progress['opened'] or meta['source'] in progress['opened']
            or meta['clip'] in progress.get('listened',[]))


def available_contacts(progress):
    if progress['step']=='arrival':return []
    return [key for key in CONTACTS if contact_known(key,progress)]


def named_later_contact(text):
    value=text.lower().replace('ё','е')
    for key,pattern in [('he',r'\bх[эе]\s*сюан[а-я]*\b'),('qi',r'\bци\s*жун[а-я]*\b')]:
        if re.search(pattern,value):return key
    return None
