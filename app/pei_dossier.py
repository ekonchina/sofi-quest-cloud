"""Вопрос о Пэй Мине открывает поиск, подтверждение находки — документ."""
import re
from .content import normalize

PEI_INTRO = ('Пэй Мин — бог войны. Его имя вы встретили в журнале архива.\n\n'
             'Сведения о нём ждут вас в запечатанном конверте. Ищите под проигрывателем.')
PEI_SPOKEN = PEI_INTRO


def _people(text):
    value=normalize(text)
    people=set()
    if re.search(r'\bп[эе][йи]?\s*мин[а-я]*\b',value):people.add('pei')
    for name,key in [('хуа чэн','hua'),('хэ сюан','he'),('ци жун','qi'),('линвэнь','linwen'),('информатор','informant')]:
        if name in value:people.add(key)
    return people


def question_topic(text, history):
    """Return pei / clarify / None; a pronoun alone is never guessed as Pei."""
    value=normalize(text)
    intent=any(word in value for word in ['досье','конверт','сведения','расскажи','расскажите','кто','такой','узнать','представь','покажи','что известно'])
    people=_people(value)
    if people=={'pei'} and (intent or len(value.split())<=3):return 'pei'
    if not intent or people:return None
    if not re.search(r'\b(его|нем|него|он|этот)\b',value) and not any(w in value for w in ['досье','конверт']):return None
    for message in reversed(history[-8:]):
        previous=_people(message['text'])
        if previous:
            return 'pei' if previous=={'pei'} else 'clarify' if len(previous)>1 else None
    return 'clarify'
