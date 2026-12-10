"""Запрос опирается на полученный след; номер главы сам по себе не нужен."""
from .contact_availability import contact_known


def request_available(request, progress):
    key=request['id']
    held=set(progress['opened'])
    done=set(progress['done'])
    heard=set(progress.get('listened', []))
    if key=='blessing':return True
    if key=='archive_sample':return False  # Образец получают вместе с конвертом 3.1.
    if key=='expertise':return 'find2' in done or 'tag' in held
    if key=='check_pei':return bool({'incident','pei'} & held) or 'A10' in heard
    if key=='check_hua':return bool({'hua','tag'} & held) or 'A09' in heard
    if key=='check_he':return 'A11' in heard and contact_known('he',progress)
    if key=='check_qi':return 'A12' in heard and contact_known('qi',progress)
    if key=='workshop':return bool({'tag','workshop','intercept'} & held) or 'uv' in done or 'A19' in heard
    if key=='trade':return bool({'tag','complaint','preorder','ledger','intercept'} & held)
    if key=='shipment':return bool({'stub','waybill','post','agent'} & held)
    if key=='observation':return bool({'stub','index','post','agent','meeting'} & held) or 'A20' in heard
    if key=='warehouse':return bool({'waybill','agent','receiver','inventory'} & held)
    return False


def available_requests(requests, progress):
    if progress['step']=='arrival':return []
    return [request['id'] for request in requests if request_available(request,progress)
            and not (request['id']=='workshop' and 'workshop' in progress['opened'])]


def repair_premature_requests(progress):
    """Only undo the two proven early panel issues, keeping their receipts."""
    if progress.get('request_access_revision')==1:return set()
    invalid=set()
    early_steps={'arrival','theft','signal','find1'}
    for receipt in progress.get('receipts',[]):
        key=receipt.get('request')
        if key not in {'check_he','expertise'} or receipt.get('step') not in early_steps:continue
        if key not in receipt.get('new_documents',[]):continue
        if any(other is not receipt and key in other.get('documents',[]) and
               (other.get('request')!=key or other.get('step') not in early_steps)
               for other in progress.get('receipts',[])):continue
        # Old issued checks remain valid if their underlying contact is known;
        # the new listening requirement applies only to future requests.
        if key == 'check_he' and contact_known('he',progress):continue
        if not request_available({'id':key},progress):invalid.add(key)
    if invalid:
        receipts=progress.get('receipts',[])
        removed=[r for r in receipts if r.get('request') in invalid]
        progress.setdefault('deferred_requests',[]).extend(
            {**r,'reason':'Панель выдала документ до появления соответствующего следа.'} for r in removed)
        progress['receipts']=[r for r in receipts if r.get('request') not in invalid]
        progress['opened']=[key for key in progress['opened'] if key not in invalid]
        progress['early']=[key for key in progress.get('early',[]) if key not in invalid]
        progress['done']=[key for key in progress['done'] if key not in {'request:'+r for r in invalid}]
        for key in invalid:progress.get('results',{}).pop('request:'+key,None)
    progress['request_access_revision']=1
    return invalid
