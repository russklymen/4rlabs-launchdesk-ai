from fastapi import FastAPI,HTTPException,UploadFile,Request
from fastapi.responses import HTMLResponse,JSONResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel,Field
from typing import Literal
import engine as e
import os, accounts
from starlette.concurrency import run_in_threadpool
accounts.setup()
app=FastAPI(title='LaunchDesk 2.02',docs_url=None,redoc_url=None)
accounts.install(app)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver']+os.getenv('DESK_HOSTS','localhost').split(','))
@app.middleware('http')
async def local_only(request:Request,call_next):
    if request.method!='GET' and request.headers.get('X-Desk')!='local':
        return JSONResponse({'detail':'Use the LaunchDesk app.'},status_code=403)
    path=request.url.path
    if path.startswith('/api/'):
        user=await run_in_threadpool(accounts.identity,request)
        if not user:return JSONResponse({'detail':'Sign in again.'},401)
        space=request.headers.get('x-workspace','')
        role=await run_in_threadpool(accounts.membership,user,space)
        if not role or (role!='admin' and (path in ('/api/team','/api/remove','/api/invite','/api/upload') or path.startswith('/api/document/'))):
            return JSONResponse({'detail':'Workspace access denied.'},403)
        request.state.space=space
        request.state.user=user
        e.workspace.set(space)
        if not e.dbpath().exists():await run_in_threadpool(e.initialize)
    response=await call_next(request)
    if path.startswith('/api/') and request.method!='GET' and response.status_code<300:
        def record():
            with accounts.directory() as c:accounts.log(c,space,user,'Requested '+path.split('/')[2])
        await run_in_threadpool(record)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Cache-Control']='no-store'
    return response
@app.get('/',response_class=HTMLResponse)
def index():return (e.ROOT/'index.html').read_text(encoding='utf8')
@app.get('/api/state')
def state(request:Request):
    data=e.snapshot()
    if not provider_allowed(request):data['providers']=[]
    return data
class Question(BaseModel):
    q:str=Field(min_length=1,max_length=1200)
    scope:str=Field(default='',max_length=64)
    manual:bool=False
    method:Literal['keyword','hybrid','semantic']='keyword'
    provider:Literal['','OpenAI','Claude']=''
@app.post('/api/chat')
def chat(data:Question,request:Request):
    check_provider(data,request)
    if not data.q.strip():raise HTTPException(400,'Please enter a question.')
    return e.chat(data.q.strip(),data.scope,data.manual,data.provider,data.method)
@app.post('/api/upload')
def upload(file:UploadFile):
    try:return e.ingest(file.file.read(8*1024**2+1),file.filename or 'upload.pdf')
    except ValueError as ex:raise HTTPException(400,str(ex))
@app.delete('/api/document/{doc}')
def remove(doc:str):
    with e.db() as c:
        if not c.execute("DELETE FROM documents WHERE id=? AND kind='PDF'",(doc,)).rowcount:raise HTTPException(404,'No uploaded PDF found.')
        c.execute('DELETE FROM chunks WHERE doc=?',(doc,))
        e.embeddings.rebuild(c)
    return {'ok':True}
class Action(BaseModel):
    action:Literal['review','resolve','up','down']
    text:str=Field(default='',max_length=2000)
@app.post('/api/event/{key}')
def update(key:int,data:Action):
    with e.db() as c:
        if data.action=='resolve':
            if not data.text.strip():raise HTTPException(400,'Enter a reply.')
            cur=c.execute("UPDATE events SET review=?,resolved=CURRENT_TIMESTAMP WHERE id=? AND route='review' AND resolved IS NULL",(data.text.strip(),key))
        elif data.action=='review':
            cur=c.execute("UPDATE events SET route='review',reason='Requested by user' WHERE id=? AND route!='review'",(key,))
        else:cur=c.execute("UPDATE events SET feedback=? WHERE id=?",(1 if data.action=='up' else -1,key))
        if not cur.rowcount:raise HTTPException(409,'This request changed. Refresh the page.')
    return {'ok':True}

@app.post('/api/compare')
def comparison(data:Question):
    # Reuse the support policy, with no providers and no event writes.
    return {m:e.decide(data.q.strip(),scope=data.scope,method=m)
            for m in ('keyword','semantic','hybrid')}

from fastapi.responses import StreamingResponse
import conversation,json

class Turn(Question):
    thread:str=Field(pattern=r'^[a-zA-Z0-9_-]{1,64}$')

@app.post('/api/stream')
def stream(data:Turn,request:Request):
    check_provider(data,request)
    if not data.q.strip():
        raise HTTPException(400,'Please enter a question.')
    def frames():
        for item in conversation.run(data.q.strip(),data.scope,data.manual,data.provider,data.method,data.thread):
            yield json.dumps(item,ensure_ascii=False)+'\n'
    return StreamingResponse(frames(),media_type='application/x-ndjson',headers={'X-Accel-Buffering':'no'})


def provider_allowed(request):
    return (request.state.user in os.getenv('DESK_PROVIDER_USERS','').lower().split(',')
            and accounts.membership(request.state.user,request.state.space)=='admin')

def check_provider(data,request):
    if data.provider and not provider_allowed(request):
        raise HTTPException(403,'Hosted calls are limited to admins.')
