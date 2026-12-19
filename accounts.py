"""Account directory, one-time invitations and workspace selection."""
import hashlib,hmac,secrets,time,sqlite3,os,contextlib
from fastapi import HTTPException,Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel,Field
import engine as e

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**17,r=8,p=1,maxmem=192*1024*1024).hex()

@contextlib.contextmanager
def directory():
    folder=e.root_data()
    folder.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(folder/'directory.sqlite3',timeout=15)
    c.row_factory=sqlite3.Row
    try:
        with c:yield c
    finally:c.close()

def setup():
    with directory() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,salt TEXT,verifier TEXT);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,name TEXT,expiry INTEGER);
        CREATE TABLE IF NOT EXISTS spaces(id TEXT PRIMARY KEY,title TEXT);
        CREATE TABLE IF NOT EXISTS members(space TEXT,name TEXT,role TEXT,PRIMARY KEY(space,name));
        CREATE TABLE IF NOT EXISTS invites(token TEXT PRIMARY KEY,space TEXT,expiry INTEGER);
        CREATE TABLE IF NOT EXISTS audit(space TEXT,name TEXT,activity TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS attempts(ip TEXT,at INTEGER);
        """)

def log(c,space,user,action):
    c.execute('INSERT INTO audit(space,name,activity) VALUES(?,?,?)',(space,user,action))

def identity(request):
    with directory() as c:
        row=c.execute('SELECT name FROM sessions WHERE token=? AND expiry>?',
                      (digest(request.cookies.get('desk_sid','')),time.time())).fetchone()
        return row[0] if row else None

def membership(user,space):
    with directory() as c:
        row=c.execute('SELECT role FROM members WHERE name=? AND space=?',(user,space)).fetchone()
        return row[0] if row else None

def create(c,name,title):
    if not title.strip():raise HTTPException(400,'Enter a workspace name.')
    key=secrets.token_hex(16)
    c.execute('INSERT INTO spaces VALUES(?,?)',(key,title.strip()))
    c.execute("INSERT INTO members VALUES(?,?,'admin')",(key,name))
    log(c,key,name,'Created workspace')
    return key

def join(c,name,token):
    row=c.execute('DELETE FROM invites WHERE token=? AND expiry>? RETURNING space',(digest(token.strip()),time.time())).fetchone()
    if not row:raise HTTPException(400,'Invalid or expired invitation.')
    if c.execute('SELECT 1 FROM members WHERE space=? AND name=?',(row[0],name)).fetchone():
        raise HTTPException(409,'Already a member.')
    c.execute("INSERT INTO members VALUES(?,?,'agent')",(row[0],name))
    log(c,row[0],name,'Joined as agent')
    return row[0]

class Credentials(BaseModel):
    name:str=Field(pattern=r'^[a-zA-Z0-9_.-]{3,48}$')
    password:str=Field(min_length=12,max_length=128)
    title:str=Field(default='',max_length=70)
    invite:str=Field(default='',max_length=100)

class Space(BaseModel):
    title:str=Field(default='',max_length=70)
    invite:str=Field(default='',max_length=100)

class Member(BaseModel):
    name:str=Field(max_length=48)

def install(app):
    @app.post('/account/{operation}')
    def access(operation:str,data:Credentials,request:Request):
        if operation not in ('register','login'):raise HTTPException(404)
        user=data.name.lower()
        ip=request.client.host if request.client else 'unknown'
        with directory() as c:
            c.execute('DELETE FROM attempts WHERE at<?',(time.time()-300,))
            if c.execute('SELECT COUNT(*) FROM attempts WHERE ip=?',(ip,)).fetchone()[0]>=20:
                raise HTTPException(429,'Try again in five minutes.')
            c.execute('INSERT INTO attempts VALUES(?,?)',(ip,time.time()))
            row=c.execute('SELECT * FROM users WHERE name=?',(user,)).fetchone()
        salt=row['salt'] if row else secrets.token_hex(16)
        key=derive(data.password,salt)
        with directory() as c:
            if operation=='register':
                if os.getenv('DESK_INVITE_ONLY')=='1' and not data.invite:
                    raise HTTPException(403,'Invitation required.')
                if not c.execute('INSERT OR IGNORE INTO users VALUES(?,?,?)',(user,salt,key)).rowcount:
                    raise HTTPException(409,'Choose another username.')
                if data.invite:join(c,user,data.invite)
                else:create(c,user,data.title)
            elif not row or not hmac.compare_digest(key,row['verifier']):
                raise HTTPException(401,'Check your username and password.')
            sid=secrets.token_urlsafe(32)
            c.execute('DELETE FROM sessions WHERE expiry<=? OR token=?',(time.time(),digest(request.cookies.get('desk_sid',''))))
            c.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(sid),user,time.time()+28800))
            result=JSONResponse({'ok':True})
            result.set_cookie('desk_sid',sid,max_age=28800,httponly=True,samesite='strict',
                              secure=request.url.scheme=='https' or os.getenv('DESK_SECURE')=='1')
            return result

    @app.post('/logout')
    def logout(request:Request):
        with directory() as c:c.execute('DELETE FROM sessions WHERE token=?',(digest(request.cookies.get('desk_sid','')),))
        result=JSONResponse({'ok':True})
        result.delete_cookie('desk_sid')
        return result

    @app.get('/session')
    def info(request:Request):
        name=identity(request)
        with directory() as c:
            spaces=c.execute('SELECT id,title,role FROM spaces JOIN members ON space=id WHERE name=? ORDER BY spaces.rowid',(name,)).fetchall()
        return dict(name=name,spaces=[dict(r) for r in spaces])

    @app.post('/spaces')
    def add(data:Space,request:Request):
        user=identity(request)
        if not user:raise HTTPException(401)
        with directory() as c:
            return dict(id=join(c,user,data.invite) if data.invite else create(c,user,data.title))

    @app.get('/api/team')
    def team(request:Request):
        key=request.state.space
        with directory() as c:
            return dict(members=[dict(r) for r in c.execute('SELECT name,role FROM members WHERE space=?',(key,))],
                        log=[dict(r) for r in c.execute('SELECT name,activity,at FROM audit WHERE space=? ORDER BY rowid DESC LIMIT 100',(key,))])

    @app.post('/api/invite')
    def invite(request:Request):
        key=request.state.space
        token=secrets.token_urlsafe(24)
        with directory() as c:
            c.execute('DELETE FROM invites WHERE expiry<=?',(time.time(),))
            c.execute('INSERT INTO invites VALUES(?,?,?)',(digest(token),key,time.time()+86400))
            log(c,key,request.state.user,'Created agent invitation')
        return dict(token=token)

    @app.post('/api/remove')
    def remove(data:Member,request:Request):
        key=request.state.space
        with directory() as c:
            if not c.execute("DELETE FROM members WHERE space=? AND name=? AND role='agent'",(key,data.name)).rowcount:
                raise HTTPException(404,'Agent unavailable.')
            c.execute('DELETE FROM invites WHERE space=?',(key,))
            log(c,key,request.state.user,'Removed '+data.name+' and revoked open invitations')
        return dict(ok=True)
