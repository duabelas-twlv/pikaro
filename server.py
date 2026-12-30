"""Pikaro! One event per process. Use a single worker and persistent local disk."""
import asyncio, json, os, secrets, sqlite3, time, re, socket, unicodedata, ipaddress
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit
from aiohttp import web, WSMsgType
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
from reports import export, read_questions

ROOT=Path(__file__).resolve().parent
HOST=os.getenv('BIND','127.0.0.1')
PORT=int(os.getenv('PORT','8787'))
BASE=os.getenv('PUBLIC_URL',f'http://127.0.0.1:{PORT}').rstrip('/')
url=urlsplit(BASE)
assert url.scheme in ('http','https') and url.netloc and not url.path and not url.query and not url.fragment and not url.username
KEY=os.getenv('PIKARO_KEY') or secrets.token_urlsafe(12)
assert len(KEY)>=12
COOKIE=secrets.token_urlsafe(32)
os.umask(0o077)
data=Path(os.getenv('PIKARO_DATA',ROOT/'data'))
data.mkdir(exist_ok=True)
db=sqlite3.connect(data/'pikaro.db',isolation_level=None)
db.executescript('''
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
CREATE TABLE IF NOT EXISTS meta(k text primary key,v text);
CREATE TABLE IF NOT EXISTS players(id text primary key,name text unique);
CREATE TABLE IF NOT EXISTS answers(i int,id text,a int,ms int,points int,primary key(i,id));
''')
def save(k,v):
    db.execute('replace into meta values(?,?)',(k,json.dumps(v)))
def load(k):
    r=db.execute('select v from meta where k=?',(k,)).fetchone()
    return json.loads(r[0]) if r else None
def now(): return time.time_ns()//1000000
def check(ok,msg='Periksa kembali isianmu.'):
    if not ok: raise ValueError(msg)
def clean(v,n):
    check(isinstance(v,str))
    s=' '.join(unicodedata.normalize('NFC',v).split())
    check(0<len(s)<=n and all(32<=ord(c)<591 or c in '–—’“”‘…•' for c in s),
          f'Isi 1–{n} karakter. Gunakan huruf Latin, angka, atau tanda baca tanpa emoji.')
    return s
def validate(q):
    check(type(q)==dict and q.get('mode') in ('each','manual','end'))
    rows=q.get('rows')
    check(type(rows)==list and 1<=len(rows)<=60,'Kuis harus berisi 1–60 soal.')
    limit=q.get('winners',3)
    check(type(limit)==int and limit in (1,3,5,10),'Pilih jumlah pemenang: 1, 3, 5 atau 10.')
    sponsor=q.get('sponsor','')
    check(isinstance(sponsor,str))
    sponsor=clean(sponsor,60) if sponsor.strip() else ''
    out=dict(winners=limit,sponsor=sponsor,title=clean(q['title'],48),event=clean(q['event'],48),mode=q['mode'],reveal=bool(q['reveal']),rows=[])
    for i,r in enumerate(rows,1):
        check(type(r)==dict and type(r['opts'])==list and len(r['opts'])==4)
        opts=[clean(s,54) for s in r['opts']]
        check(len(set(x.casefold() for x in opts))==4,f'Soal {i} punya pilihan yang sama.')
        check(type(r['key'])==int and 0<=r['key']<4 and type(r['sec'])==int and 5<=r['sec']<=120,
              f'Periksa kunci dan waktu soal {i} (5–120 detik).')
        out['rows'].append(dict(text=clean(r['text'],150),opts=opts,key=r['key'],sec=r['sec']))
    return out
s=load('game')
people=dict(db.execute('select id,name from players order by rowid'))
names={x.casefold() for x in people.values()}
answers={(i,p):(a,t,v) for i,p,a,t,v in db.execute('select * from answers')}
peers={}
def ranking():
    stats={p:dict(name=n,score=0,correct=0,done=0,ms=0) for p,n in people.items()}
    for (_,p),(_,t,pts) in answers.items():
        u=stats[p];u['done']+=1;u['score']+=pts
        if pts: u['correct']+=1;u['ms']+=t
    ordered=sorted(stats,key=lambda p:(-stats[p]['score'],-stats[p]['correct'],stats[p]['ms']))
    for rank,p in enumerate(ordered,1): stats[p]['rank']=rank
    return stats,[stats[p] for p in ordered]
stats,board=ranking()
def counts(i):
    c=[0]*4
    for p in people:
        a=answers.get((i,p))
        if a:c[a[0]]+=1
    return c
def state(role,p):
    if not s:return dict(phase='empty')
    phase=s['phase'];q=s['quiz'];i=s['i'];r=q['rows'][i]
    v=dict(phase=phase,pin=s['pin'],event=q['event'],title=q['title'],i=i,n=len(q['rows']),mode=q['mode'],
           winners=q.get('winners',3),sponsor=q.get('sponsor',''),start=s['start'],end=s['end'],total=len(people),now=now(),base=BASE,rev=s['rev'])
    if phase in ('open','result'):
        v.update(text=r['text'],opts=r['opts'],sec=r['sec'])
    if phase=='result' and (q['reveal'] or role=='host'):
        v.update(key=r['key'],dist=s['dist'])
    if role=='host' or phase in ('rank','final'):
        v['board']=board[:5] if phase!='final' else [b for b in board[:q.get('winners',3)] if b['score']>0]
    if role=='player':
        a=answers.get((i,p))
        v.update(name=people[p],choice=a[0] if a else None)
        if phase in ('rank','final'): v['me']=stats[p]
        if phase=='result' and q['reveal']:v['gain']=a[2] if a else 0
    if role!='player':v['answered']=sum(counts(i))
    return v
def push(w,msg):
    queue=peers[w][2]
    if queue.full():
        asyncio.create_task(w.close())
    else:queue.put_nowait(msg)
def broadcast():
    for w,(role,p,_) in peers.items():
        if role=='stage' and p!=s['pin']:push(w,dict(phase='expired'))
        elif role!='player' or p in people: push(w,state(role,p))
        else:push(w,dict(phase='expired'))
def change(phase):
    global stats,board
    s['phase']=phase;s['rev']+=1
    if phase in ('result','final'):
        stats,board=ranking();s['dist']=counts(s['i'])
    save('game',s);broadcast()
def expire():
    if s and s['phase']=='open' and now()>=s['end']:change('result')
def control(d):
    global s,stats,board
    op=d['op']
    if op=='save':
        save('draft',validate(d['quiz']));return {}
    if op=='new':
        check(not s or s['phase']=='final','Masih ada sesi yang berjalan.')
        q=validate(d['quiz'])
        pin=str(100000+secrets.randbelow(900000))
        while s and pin==s['pin']:pin=str(100000+secrets.randbelow(900000))
        s=dict(quiz=q,phase='lobby',i=-1,start=0,end=0,pin=pin,created=now(),rev=0)
        db.execute('begin')
        db.execute('delete from answers');db.execute('delete from players')
        save('draft',q);save('game',s);db.execute('commit')
        people.clear();names.clear();answers.clear();stats,board=ranking()
        broadcast();return dict(pin=pin)
    expire()
    check(s and d.get('pin')==s['pin'] and d.get('rev')==s['rev'],'Status sesi berubah. Coba lagi.')
    phase=s['phase'];q=s['quiz'];last=s['i']==len(q['rows'])-1
    if op=='close' and phase=='open': change('result')
    elif op=='rank' and phase=='result' and q['mode']!='end':change('rank')
    elif op=='stop' and phase!='final':change('final')
    elif op=='next' and phase in ('lobby','result','rank') and not (phase=='result' and q['mode']=='each'):
        check(people,'Tunggu peserta bergabung dulu.')
        if last:change('final')
        else:
            s['i']+=1;s['start']=now()+3000;s['end']=s['start']+1000*q['rows'][s['i']]['sec']
            change('open')
    else:raise ValueError('Langkah ini tidak tersedia.')
    return {}
def answer(d,p):
    t=now()
    check(s and p in people and s['pin']==d.get('pin') and s['phase']=='open' and d.get('i')==s['i']
          and s['start']<=t<s['end'],'Waktu menjawab sudah ditutup.')
    i=s['i'];r=s['quiz']['rows'][i];a=d['a']
    check(type(a)==int and 0<=a<4)
    if (i,p) not in answers:
        elapsed=t-s['start']
        pts=1000-round(500*elapsed/(1000*r['sec'])) if a==r['key'] else 0
        db.execute('insert into answers values(?,?,?,?,?)',(i,p,a,elapsed,pts))
        answers[i,p]=(a,elapsed,pts)
    return dict(ack=answers[i,p][0],i=i)
async def clock():
    previous=None
    while True:
        await asyncio.sleep(.2);expire()
        if not s:continue
        val=(s['pin'],len(people),sum(counts(s['i'])))
        if previous!=val:
            previous=val
            for w,(role,_,_) in peers.items():
                if role=='host' or (role=='stage' and peers[w][1]==s['pin']):push(w,dict(total=val[1],answered=val[2]))
async def writer(w,q):
    while True:await w.send_json(await q.get())
def auth(req):return req.cookies.get('pk_host')==COOKIE
async def ws(req):
    role=req.query.get('role');pin=req.query.get('pin')
    if role not in ('host','stage','player') or (role=='host' and not auth(req)):raise web.HTTPForbidden()
    w=web.WebSocketResponse(heartbeat=25,max_msg_size=2048,compress=False)
    await w.prepare(req)
    p=pin if role=='stage' else req.cookies.get('pk_id')
    if role!='host' and (not s or pin!=s['pin'] or (role=='player' and p not in people)):
        await w.send_json(dict(phase='expired'));await w.close();return w
    queue=asyncio.Queue(32);peers[w]=(role,p,queue)
    task=asyncio.create_task(writer(w,queue))
    try:
        expire();push(w,state(role,p))
        async for msg in w:
            if msg.type!=WSMsgType.TEXT:break
            try:
                d=msg.json()
                if d.get('op')=='sync':push(w,dict(clock=now(),sent=d['sent']))
                elif role=='player':push(w,answer(d,p))
            except (KeyError,ValueError,TypeError,AttributeError) as e:
                push(w,dict(error=str(e) if type(e)==ValueError else 'Jawaban tidak valid.'))
    finally:
        peers.pop(w,None);task.cancel()
    return w


def qr():
    code=QRCode(None,QRErrorCorrectLevel.M)
    code.addData(BASE+'/?pin='+s['pin']);code.make()
    side=len(code.modules)+8
    path=''.join(f'M{x+4} {y+4}h1v1h-1Z' for y,row in enumerate(code.modules) for x,b in enumerate(row) if b)
    return web.Response(content_type='image/svg+xml',text=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><path fill="#102f2c" d="{path}"/></svg>')
# The origin is only exposed on loopback behind Cloudflare Tunnel.
# Never trust a forwarded address on a non-production direct deployment.
_login_attempts={}
def login_allowed(req):
    addr=req.headers.get('CF-Connecting-IP','') if os.getenv('PIKARO_PRODUCTION')=='1' else ''
    try: addr=str(ipaddress.ip_address(addr))
    except ValueError: addr=req.remote or 'unknown'
    t=time.monotonic()
    if len(_login_attempts)>=4096:
        for k,q in list(_login_attempts.items()):
            if not q or q[-1]<=t-60: _login_attempts.pop(k,None)
        if addr not in _login_attempts and len(_login_attempts)>=4096:return False,addr
    q=_login_attempts.setdefault(addr,deque())
    while q and q[0]<=t-60:q.popleft()
    if len(q)>=5:return False,addr
    q.append(t)
    return True,addr
def cookie(resp,key,value):
    resp.set_cookie(key,value,httponly=True,secure=url.scheme=='https',samesite='Strict',max_age=86400)
async def api(req):
    op=req.match_info['op']
    if op=='join':
        d=await req.json()
        check(s and s['pin']==d.get('pin'),'PIN tidak ditemukan. Cek lagi layar utama.')
        p=req.cookies.get('pk_id')
        if p not in people:
            check(s['phase']=='lobby','Pendaftaran sudah ditutup.')
            check(len(people)<1500,'Sesi sudah penuh.')
            name=clean(d.get('name'),20)
            check(name.casefold() not in names,'Nama sudah dipakai. Tambahkan inisial atau angka.')
            p=secrets.token_urlsafe(24)
            db.execute('insert into players values(?,?)',(p,name));people[p]=name;names.add(name.casefold())
        r=web.json_response(dict(pin=s['pin']));cookie(r,'pk_id',p);return r
    if op=='login':
        if req.method!='POST':raise web.HTTPMethodNotAllowed(req.method,['POST'])
        allowed,addr=login_allowed(req)
        if not allowed:
            return web.json_response({'error':'Terlalu banyak percobaan. Coba lagi dalam satu menit.'},status=429,headers={'Retry-After':'60'})
        d=await req.json()
        if not secrets.compare_digest(str(d.get('key','')).encode(),KEY.encode()):
            await asyncio.sleep(1);raise ValueError('Kata sandi pemandu salah.')
        _login_attempts.pop(addr,None)
        r=web.json_response({});cookie(r,'pk_host',COOKIE);return r
    if not auth(req): raise web.HTTPForbidden()
    if op=='info':return web.json_response(dict(quiz=load('draft'),phase=s and s['phase']))
    if op=='command':return web.json_response(control(await req.json()))
    if op=='upload':
        try:rows=await asyncio.to_thread(read_questions,await req.read())
        except Exception:raise ValueError('Format Excel tidak sesuai. Gunakan contoh dan periksa semua baris.')
        return web.json_response(validate(dict(title='Kuis',event='Acara',mode='end',reveal=True,rows=rows)))
    if op in ('pdf','xlsx','contoh'):
        if op!='contoh':check(s and s['phase']=='final','Sesi belum selesai.')
        ext='pdf' if op=='pdf' else 'xlsx'
        payload=await asyncio.to_thread(export,op,s,board[:],dict(answers),dict(people))
        return web.Response(body=payload,headers={'Content-Disposition':f'attachment; filename="Pikaro-{"Soal" if op=="contoh" else "Hasil"}-{s["pin"] if s and op!="contoh" else "Contoh"}.{ext}"'},content_type='application/pdf' if ext=='pdf' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    raise web.HTTPNotFound()
@web.middleware
async def guard(req,handler):
    if req.host!=url.netloc or (req.method=='POST' or req.path=='/ws') and req.headers.get('Origin')!=BASE:
        raise web.HTTPForbidden(text='Gunakan alamat resmi Pikaro.')
    try:r=await handler(req)
    except (ValueError,KeyError,TypeError,AttributeError) as e:
        r=web.json_response(dict(error=str(e) if type(e)==ValueError else 'Data tidak valid.'),status=400)
    if not r.prepared:
        r.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Cache-Control':'no-store' if req.path.startswith('/api') or req.path=='/qr' else 'no-cache',
        'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' "+BASE.replace('http','ws',1)+"; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
    return r
async def files(req):
    name=req.path[1:]
    if name=='qr' and s and req.query.get('pin')==s['pin']:return qr()
    if name in ('','pemandu','layar'):name='index.html'
    if name not in ('index.html','app.js','style.css','musik.mp3','DMSans_400Regular.ttf','DMSans_700Bold.ttf','ikon.svg'): raise web.HTTPNotFound()
    return web.FileResponse(ROOT/'web'/name,headers={'Content-Type':'font/ttf'} if name.endswith('.ttf') else None)
async def life(app):
    task=asyncio.create_task(clock())
    yield
    task.cancel()
async def shutdown(app):
    await asyncio.gather(*(w.close(code=1001) for w in list(peers)),return_exceptions=True)
app=web.Application(middlewares=[guard],client_max_size=512*1024)
app.cleanup_ctx.append(life);app.on_shutdown.append(shutdown)
app.router.add_get('/ws',ws)
app.router.add_route('*','/api/{op}',api)
app.router.add_get('/{file:.*}',files)
if __name__=='__main__':
    if os.getenv('PIKARO_PRODUCTION')=='1':
        print(f'Pikaro! v1.0.0 | {BASE}/pemandu | Production',flush=True)
    else:
        print(f'\nPikaro!   {BASE}/pemandu\nKode pemandu (rahasia)   {KEY}\nPeserta   {BASE}\n',flush=True)
    web.run_app(app,host=HOST,port=PORT,backlog=2048,access_log=None)

