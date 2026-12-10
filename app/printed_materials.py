"""Актуальные отпечатанные документы для просмотра в пульте."""
from pathlib import Path

PRINTED_FILES = {
    'memo_sofi': '1.01 Памятка Софи.pdf',
    'memo_katya': '1.02 Памятка Кати.pdf',
    'memo_marianna': '1.03 Памятка Марианны.pdf',
    'memo_eliza': '1.04 Памятка Элизы.pdf',
    'rules': '1.05 Правила расследования.pdf',
    'linwen_pass': '1.06 Служебный пропуск Линвэнь.pdf',
    'control_stamps': '1.07 Три бумажных оттиска.pdf',
    'dictionary': '1.08 Словарь духовной сети.pdf',
    'expert_guide': '1.09 Инструкция эксперта.pdf',
    'passport': '2.01 Справка о свитке и пропаже.pdf',
    'incident': '2.02 Журнал посещений архива.pdf',
    'pei': '2.03 Досье Пэй Мина.pdf',
    'check_pei': '2.04 Проверка показаний Пэй Мина.pdf',
    'false_pass': '2.06 Предъявленный пропуск № 27.pdf',
    'stub': '2.07 Корешок архива № 94.pdf',
    'archive_pass': '2.08 Архивный образец курьерского пропуска № 27.pdf',
    'tag': '3.01 Рекламная бирка с бабочкой.pdf',
    'hua': '3.02 Досье Хуа Чэна.pdf',
    'check_hua': '3.03 Проверка показаний Хуа Чэна.pdf',
    'expertise': '3.04 Заключение эксперта.pdf',
    'workshop': '3.05 Реестр мастерской.pdf',
    'he': '3.06 Досье Хэ Сюаня.pdf',
    'check_he': '3.07 Проверка показаний Хэ Сюаня.pdf',
    'he_receipt': '3.08 Ресторанный счёт Хэ Сюаня.pdf',
    'complaint': '4.01 Жалоба Лань с квитанцией.pdf',
    'ledger': '4.02 Торговая книга.pdf',
    'preorder': '4.03 Объявление о предзаказе.pdf',
    'intercept': '5.01 Перехват переписки.pdf',
    'waybill': '5.02 Курьерская накладная.pdf',
    'index': '5.03 Индекс торгового наблюдения.pdf',
    'archive_request': '5.04 Запрос архивных сведений.pdf',
    'post': '5.05 Запись грузового поста.pdf',
    'crossing': '5.06 Журнал переходов.pdf',
    'agent': '5.07 Маршрутный журнал агента.pdf',
    'meeting': '5.08 Журнал встреч.pdf',
    'identification': '5.09 Опознание и опрос.pdf',
    'receiver': '5.10 Талон получателя № 94.pdf',
    'worksheet': '5.11 Рабочий лист следствия.pdf',
    'qi': '5.12 Досье Ци Жуна.pdf',
    'check_qi': '5.13 Проверка показаний Ци Жуна.pdf',
    'message10': '6.01 Послание Се Ляня.pdf',
    'inventory': '6.02 Опись склада.pdf',
    'threads': '6.03 Контрольные нити.pdf',
    'return_act': '6.04 Акт возврата.pdf',
    'outer_card': '6.05 Карточка финального свитка.pdf',
    'blessing': '6.06 Свадебное благословение.pdf',
}

CARD_IDS = {f'{side}_{person}' for side in ('card', 'role')
            for person in ('sofi', 'katya', 'marianna', 'eliza')}

# Page numbers in the one authoritative 39-page print file. The first four
# copies of the rules occupy pages 3–6; later pages follow the cut index.
_FINAL_SHEET_PAGES = {
    '1.01':1, '1.02':1, '1.03':2, '1.04':2, '1.05':3,
    '1.06':7, '1.07':34, '1.08':7, '1.09':8,
    '2.01':8, '2.02':9, '2.03':10, '2.04':10,
    '2.06':12, '2.07':11, '2.08':12,
    '3.01':13, '3.02':13, '3.03':14, '3.04':14,
    '3.05':15, '3.06':15, '3.07':16, '3.08':17,
    '4.01':18, '4.02':19, '4.03':16,
    '5.01':20, '5.02':20, '5.03':21, '5.04':22,
    '5.05':23, '5.06':24, '5.07':25, '5.08':26,
    '5.09':27, '5.10':11, '5.11':28, '5.12':22,
    '5.13':29, '6.01':29, '6.02':30, '6.03':31,
    '6.04':32, '6.05':33, '6.06':37,
}
FINAL_PAGES = {key:_FINAL_SHEET_PAGES[filename.split(' ', 1)[0]]
               for key, filename in PRINTED_FILES.items()}
FINAL_PAGES.update({key:(38 if key.startswith('card_') else 39) for key in CARD_IDS})
FINAL_PDF = Path('output/final/Квест Софи — ИТОГОВЫЙ КОМПЛЕКТ.pdf')


def printed_pdf(root, key):
    if key in CARD_IDS or key in PRINTED_FILES:
        return Path(root) / FINAL_PDF
    raise ValueError('Неизвестный печатный материал')


def printed_image(root, key):
    if key not in PRINTED_FILES and key not in CARD_IDS:
        raise ValueError('Неизвестный печатный материал')
    return Path(root) / 'app/assets/handouts/printed' / (key + '.webp')
