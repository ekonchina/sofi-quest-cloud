"""Пояснения к полученным бумагам; без новых свидетельств и скрытых документов."""
from .content import normalize
from .complaint_parcel import complaint_answer


IDENTITY_REPLY = ('Пропуск действует на предъявителя. По правилам стража проверяет оттиск, '
                  'но не имя и не реестр допуска. В журнале отмечено, что оттиск приняли. '
                  'Имя и лицо посетителя не зарегистрировали, поэтому по этим бумагам установить его личность нельзя.')
PRESENTED_RIGHTS_REPLY = ('На предъявленной копии указаны доступ в хранилище свадебных благословений '
                          'и разрешение вынести один служебный пакет. В журнале отмечено, что разрешение на вынос предъявили. '
                          'Это объясняет, по какой бумаге выпустили пакет. Подлинность самого пропуска ещё требует проверки.')
OFFICIAL_RIGHTS_REPLY = ('В официальном образце пропуска номер двадцать семь указан допуск только в приёмную; '
                         'вынос имущества запрещён. На предъявленной копии указаны хранилище и один служебный пакет. '
                         'Условия в этих документах расходятся.')
TICKET_REPLY = ('По правилам при выносе пакета оформляют две связанные бумаги с одним номером и общей печатью. '
                'Корешок остаётся в архиве — он сейчас у вас. А талон получателя курьер забирает с собой: '
                'по нему можно получить пакет на складе.')
RECIPIENT_REPLY = ('По правилам талон получателя забирает курьер, чтобы получить пакет на складе. '
                   'У вас пока только архивный корешок номер девяносто четыре. '
                   'У кого сейчас талон получателя и где его искать, по полученным бумагам неизвестно.')
PACKAGE_REPLY = ('Да, масса сто восемьдесят граммов и красная нить совпадают с описанием упаковки свитка '
                 'в архивной справке. Два узла указаны в справке, но не в корешке. '
                 'В корешке записан закрытый пакет: его содержимое не проверяли. '
                 'Совпадение даёт основание проверять связь пакета со свитком, но само по себе не доказывает, '
                 'что внутри был именно он, и не устанавливает личность курьера.')


def document_answer(text, opened):
    """Return a named reply only when its supporting papers are already held."""
    prepared=complaint_answer(text,opened)
    if prepared:return prepared
    value = normalize(text)
    held = set(opened)
    if not {'rules', 'stub'} <= held:
        return None
    reply = None
    topic = None
    speaker = 'Алиса'
    ticket = any(word in value for word in ['талон', 'кореш'])
    if ticket:
        other = any(word in value for word in ['получател', 'втор', 'другую часть', 'другая часть'])
        where = any(word in value for word in ['где', 'искать', 'найти', 'у кого'])
        if other and where:
            topic = 'recipient'
            reply = ('Талон получателя уже у вас. Это вторая бумага с тем же номером девяносто четыре.'
                     if 'receiver' in held else RECIPIENT_REPLY)
        elif any(word in value for word in ['что', 'зачем', 'поясни', 'объясни', 'означает', 'такое']):
            reply = TICKET_REPLY
            topic = 'ticket'
    pass_scope = any(word in value for word in ['пропуск', 'посетител', 'курьер', 'человек в капюшоне'])
    if reply is None and pass_scope and {'incident', 'false_pass'} <= held:
        identity = any(word in value for word in ['имя', 'лицо', 'личност'])
        if identity and any(word in value for word in ['почему', 'как', 'зачем']):
            reply, speaker = IDENTITY_REPLY, 'Дежурный Небесной канцелярии'
            topic = 'identity'
        elif 'пропуск' in value and any(word in value for word in [
                'права', 'право', 'вынос', 'вынес', 'выпуст', 'допуск', 'доступ', 'разреш', 'хранилищ']):
            reply = OFFICIAL_RIGHTS_REPLY if 'archive_pass' in held else PRESENTED_RIGHTS_REPLY
            speaker = 'Дежурный Небесной канцелярии'
            topic = 'pass_rights'
    if reply is None and 'passport' in held:
        package = any(word in value for word in ['180', 'сто восемьдесят', 'грамм', 'масс', 'красная нить', 'красной нити'])
        checking = any(word in value for word in ['совпад', 'сравн', 'свит', 'описан', 'это тот'])
        if package and checking:
            reply = PACKAGE_REPLY
            topic = 'package'
    traders_question=('торгов' in value and 'призрачн' in value) or any(
        wording in value for wording in ['кто такие торговцы','кто эти торговцы','что за торговцы','расскажи о торговцах'])
    if reply is None and 'message1' in held and traders_question:
        topic = 'traders'
        reply = ('Речь о продавцах и посредниках из Призрачного города, которые за плату обещают достать небесные благословения. '
                 'Канцелярия выдаёт благословения бесплатно и таких посредников не назначала. Поэтому я проверяю их деятельность.\n\n'
                 'Когда я услышал о пропаже свадебного свитка, то решил связаться с вами: в обоих делах речь идёт о небесных благословениях. '
                 'Это повод для проверки. Связь торговцев с человеком, вынесшим пакет из архива, ещё нужно установить.')
    if not reply:
        return None
    if topic in {'ticket', 'recipient', 'package', 'traders'}:
        speaker = 'Неизвестный информатор'
    labels = {
        'identity': 'почему при пропуске на предъявителя не зарегистрированы имя и лицо',
        'pass_rights': 'какие права указаны в предъявленном пропуске и на каком основании выпустили пакет',
        'ticket': 'что за корешок № 94 и как устроены две связанные бумаги на пакет',
        'recipient': 'что известно о второй части талона по уже полученным документам',
        'package': 'совпадение массы и красной нити; границы вывода о содержимом пакета',
        'traders': 'наблюдение за торговцами Призрачного города; связь с кражей пока является версией',
    }
    return {'speaker': speaker, 'text': reply, 'todo_label': 'Озвучка TODO · ' + labels[topic],
            'topic': topic, 'todo': True, 'draft_text': reply}
