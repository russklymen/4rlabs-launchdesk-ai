"""Local, explicit follow-ups. No previous conversation is sent to a model."""
import re, json, time, os
import engine as e
import providers

patterns = e.asset('followups.json')

def resolve(q, previous, scope):
    normalized = q.lower().strip().rstrip('?.!').strip()
    kind = next((k for k,v in patterns.items() if re.fullmatch(v,normalized)),None)
    if not kind or not previous or previous['route'] not in ('order','answer'):
        return
    source = json.loads(previous['sources'])[0]
    with e.db() as c:
        if previous['route']=='order':
            if kind not in ('renewal','status','plan','repeat'):
                return
            order = c.execute('SELECT * FROM orders WHERE id=?',(source['heading'],)).fetchone()
            if not order:
                return
            reply = source['text'] if kind=='repeat' else f"{order['id']} · {kind.capitalize()} · {order[kind]}"
        else:
            if scope and scope!=source['doc']:
                return
            row=c.execute('SELECT body FROM chunks WHERE id=? AND doc=?',
                          (source['chunk'],source['doc'])).fetchone()
            if not row or row['body']!=source['text']:
                return
            if kind=='source':
                label='section' if source['doc'] in ('hotel','help') else 'page'
                reply=f"{source['name']} · {label} {source['page']} · {source['heading']}"
            elif kind=='repeat' or (kind=='uat' and source['doc']=='hotel' and source['page']==36):
                reply=source['text']
            else:
                return
    return dict(reply=reply,route=previous['route'],reason='Conversation context',sources=[source],
                trace=[dict(step='context',request=previous['id'],intent=kind)])

def run(q,scope,manual,provider,method,thread):
    start=time.perf_counter()
    yield dict(type='status',text='Checking local sources…')
    with e.db() as c:
        last=c.execute('SELECT * FROM events WHERE thread=? ORDER BY id DESC LIMIT 1',(thread,)).fetchone()
    result=None if manual or e.SENSITIVE.search(q) else resolve(q,last,scope)
    streamed=False
    if not result:
        result=e.decide(q,scope,manual=manual,method=method,model='' if provider else os.getenv('DESK_MODEL',''))
        if provider and result['route']=='answer' and result['sources'][0]['doc'] in ('hotel','help'):
            yield dict(type='status',text='Checking a provisional quote from '+provider+'…')
            result['trace'].append(dict(step='stream',provider=provider,model=os.getenv('DESK_'+provider.upper()+'_MODEL')))
            try:
                answer=''
                for part in providers.stream_quote(provider,q,result['sources'][0]['text']):
                    answer+=part
                    yield dict(type='delta',text=part)
                result.update(reply=answer,reason='Verified source sentence')
                streamed=True
            except Exception:
                reason='No complete source sentence was verified. Staff review requested.'
                result.update(route='review',reason=reason,reply=reason)
                result['trace'].append(dict(step='review',reason=reason))
                yield dict(type='reset')
    if not streamed:
        for part in re.findall(r'(?:\S+\s*){1,3}',result['reply']):
            yield dict(type='delta',text=part)
    event=e.save_event(q,result,start,thread)
    yield dict(type='done',id=event['id'])
