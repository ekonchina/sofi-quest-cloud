"""Самостоятельное изучение находки и помощь только по вопросу."""
from .content import normalize

STUDY_CUE = ('Вы нашли конверт информатора. Рассмотрите предъявленный пропуск, официальный образец и грузовой талон. '
             'Что из них можно узнать? Что требует проверки?')
SAMPLE_GUIDANCE = ('Официальный образец пропуска № 27 лежит в конверте информатора вместе с предъявленным пропуском. '
                   'Сравните оба документа и контрольный оттиск Линвэнь.')
COMPARE_GUIDANCE = ('Оба пропуска у вас. Сопоставьте их между собой и с контрольными оттисками, '
                    'затем отметьте, что удалось проверить.')


def sample_question(text):
    query=normalize(text)
    if 'пропуск линвэнь' in query or 'пропуск линвень' in query:return False
    explicit=any(w in query for w in ['образец','образц','эталон']) and any(w in query for w in ['пропуск','курьер','27'])
    checking='пропуск' in query and any(w in query for w in ['провер','сравн'])
    return explicit or checking


def sample_request(text):
    query=normalize(text)
    if not sample_question(text) or any(word in query for word in ['как ','можно ли','есть ли']):return False
    return any(word in query for word in ['запрос','нужен','нужна','нужно','дайте','предостав','пришл','получить','вышл','отправ','передай'])
