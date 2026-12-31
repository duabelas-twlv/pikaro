"""Pikaro! One event per process. Use a single worker and persistent local disk."""
import asyncio, json, os, secrets, sqlite3, time, re, socket, unicodedata, ipaddress
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit
from aiohttp import web, WSMsgType
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
from reports import export, read_questions
from analytics import Analytics, report_file
from images import encode, valid_id, MAX, compact_image
from functools import lru_cache

ROOT=Path(__file__).resolve().parent
HOST=os.getenv('BIND','127.0.0.1')
PORT=int(os.getenv('PORT','8787'))
BASE=os.getenv('PUBLIC_URL',f'http://127.0.0.1:{PORT}').rstrip('/')
url=urlsplit(BASE)
assert url.scheme in ('http','https') and url.netloc and not url.path and not url.query and not url.fragment and not url.username
KEY=os.getenv('PIKARO_KEY') or secrets.token_urlsafe(12)
assert len(KEY)>=12
COOKIE=secrets.token_urlsafe(32)
OWNER=os.getenv("PIKARO_OWNER") or secrets.token_urlsafe(24)
assert len(OWNER)>=12 and OWNER!=KEY
owner_sessions={}
os.umask(0o077)
data=Path(os.getenv('PIKARO_DATA',ROOT/'data'))
data.mkdir(exist_ok=True)
images=data/'images';images.mkdir(exist_ok=True)
audit=Analytics(data/'analytics.db',os.getenv('PIKARO_PRODUCTION')=='1')
image_slots=asyncio.Semaphore(2)
seen=set();image_failures=set()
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
def validate(q,ready=False):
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
        kind=r.get('kind','text');img=r.get('image','');filename=r.get('filename','')
        check(kind in ('text','mixed','image'),f'Tipe soal {i} tidak valid.')
        check(isinstance(filename,str) and len(filename)<=120 and not any(ord(c)<32 for c in filename),'Nama file tidak valid.')
        check(not img or valid_id(img) and (images/(img+'.webp')).is_file(),f'Gambar soal {i} tidak ditemukan.')
        check(kind!='text' or not img,f'Soal {i}: ubah tipe atau hapus gambar.')
        if ready:check(kind=='text' or img,f'Soal {i}: gambar belum tersedia.')
        out['rows'].append(dict(text=clean(r['text'],150),opts=opts,key=r['key'],sec=r['sec'],kind=kind,image=img,filename=filename))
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
@lru_cache(maxsize=16)
def participant_image(ident):
    return compact_image((images/(ident+'.webp')).read_bytes())
def preparation_ms(image,n):
    if not image:return 3000
    return 10000 if n<=100 else 20000 if n<=500 else 25000
def state(role,p):
    if not s:return dict(phase='empty')
    phase=s['phase'];q=s['quiz'];i=s['i'];r=q['rows'][i]
    v=dict(phase=phase,pin=s['pin'],event=q['event'],title=q['title'],i=i,n=len(q['rows']),mode=q['mode'],
           winners=q.get('winners',3),sponsor=q.get('sponsor',''),start=s['start'],end=s['end'],prep=s.get('prep',0),total=len(people),now=now(),base=BASE,rev=s['rev'])
    if phase in ('open','result'):
        v.update(text=r['text'],opts=r['opts'],sec=r['sec'],image=('/live-image/'+s['image_token']+('/player.webp' if role=='player' else '/stage.webp')) if r.get('image') and s.get('image_token') else '')
    if phase=='result' and (q['reveal'] or role=='host'):
        v.update(key=r['key'],dist=s['dist'])
    if role=='host' or phase in ('rank','final'):
        v['board']=board[:5] if phase!='final' else [b for b in board[:q.get('winners',3)] if b['score']>0]
    if role=='player':
        a=answers.get((i,p))
        v.update(name=people[p],choice=a[0] if a else None)
        if phase in ('rank','final'): v['me']=stats[p]
        if phase=='result' and q['reveal']:v['gain']=a[2] if a else 0
    if role!='player':v['answered']=sum(counts(i));v['imageFailures']=sum(j==i for j,p in image_failures)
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
def cleanup_images():
    refs={r.get('image') for q in [load('draft'),s['quiz'] if s else None] if q for r in q.get('rows',[])}
    cutoff=time.time()-86400
    for path in images.glob('*.webp'):
        if path.stem not in refs and path.stat().st_mtime<cutoff:path.unlink(missing_ok=True)
def snapshot_safe():
    try:audit.snapshot(s,people,answers)
    except sqlite3.Error:audit.snapshot_errors+=1
def change(phase):
    global stats,board
    s['phase']=phase;s['rev']+=1
    if phase in ('result','final'):
        stats,board=ranking();s['dist']=counts(s['i'])
    save('game',s);snapshot_safe();broadcast()
def expire():
    if s and s['phase']=='open' and now()>=s['end']:change('result')
def control(d):
    global s,stats,board
    op=d['op']
    if op=='save':
        save('draft',validate(d['quiz']));return {}
    if op=='new':
        check(not s or s['phase']=='final','Masih ada sesi yang berjalan.')
        q=validate(d['quiz'],ready=True)
        pin=str(100000+secrets.randbelow(900000))
        while s and pin==s['pin']:pin=str(100000+secrets.randbelow(900000))
        s=dict(quiz=q,phase='lobby',i=-1,start=0,end=0,pin=pin,created=now(),rev=0)
        db.execute('begin')
        db.execute('delete from answers');db.execute('delete from players')
        save('draft',q);save('game',s);db.execute('commit')
        people.clear();names.clear();answers.clear();seen.clear();image_failures.clear();stats,board=ranking();snapshot_safe()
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
            ident=q['rows'][s['i']+1].get('image')
            if ident:participant_image(ident)
            s['i']+=1
            s['image_token']=secrets.token_urlsafe(24) if ident else ''
            s['prep']=preparation_ms(ident,len(people));s['start']=now()+s['prep'];s['end']=s['start']+1000*q['rows'][s['i']]['sec']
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
        val=(s['pin'],len(people),sum(counts(s['i'])),sum(j==s['i'] for j,p in image_failures))
        if previous!=val:
            previous=val
            if s['phase']=='lobby':snapshot_safe()
            for w,(role,_,_) in peers.items():
                if role=='host' or (role=='stage' and peers[w][1]==s['pin']):push(w,dict(total=val[1],answered=val[2],imageFailures=val[3]))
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
    if role=='player':
        if p in seen:audit.log(req,'Peserta','reconnect',s)
        seen.add(p)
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
    code.addData(BASE+'/?pin='+s['pin']+'&src=qr');code.make()
    side=len(code.modules)+8
    path=''.join(f'M{x+4} {y+4}h1v1h-1Z' for y,row in enumerate(code.modules) for x,b in enumerate(row) if b)
    return web.Response(content_type='image/svg+xml',text=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><path fill="#102f2c" d="{path}"/></svg>')
# The origin is only exposed on loopback behind Cloudflare Tunnel.
# Never trust a forwarded address on a non-production direct deployment.
_login_attempts={}
def login_allowed(req,scope='host'):
    addr=req.headers.get('CF-Connecting-IP','') if os.getenv('PIKARO_PRODUCTION')=='1' else ''
    try: addr=str(ipaddress.ip_address(addr))
    except ValueError: addr=req.remote or 'unknown'
    addr=scope+':'+addr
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
def owner_auth(req):return owner_sessions.get(req.cookies.get('pk_owner',''),0)>time.time()
def visitor_cookie(req,r):
    if 'analytics_bid' in req and req.cookies.get('pk_visit')!=req['analytics_bid']:
        r.set_cookie('pk_visit',req['analytics_bid'],httponly=True,secure=url.scheme=='https',samesite='Lax',max_age=30*86400)
async def api(req):
    op=req.match_info['op']
    reads={'info','pdf','xlsx','contoh','owner-report','owner-pdf','owner-xlsx'}
    if req.method!=('GET' if op in reads else 'POST'):raise web.HTTPMethodNotAllowed(req.method,['GET' if op in reads else 'POST'])
    if op=='owner-login':
        allowed,addr=login_allowed(req,'owner')
        if not allowed:
            audit.log(req,'Pemilik','login dibatasi');return web.json_response({'error':'Terlalu banyak percobaan.'},status=429)
        d=await req.json()
        if not secrets.compare_digest(str(d.get('key','')).encode(),OWNER.encode()):
            audit.log(req,'Pemilik','login gagal');await asyncio.sleep(1);raise ValueError('Kata sandi pemilik salah.')
        _login_attempts.pop(addr,None)
        for token,expiry in list(owner_sessions.items()):
            if expiry<=time.time():owner_sessions.pop(token,None)
        if len(owner_sessions)>=32:owner_sessions.pop(next(iter(owner_sessions)))
        token=secrets.token_urlsafe(32);owner_sessions[token]=time.time()+86400
        audit.log(req,'Pemilik','login berhasil');r=web.json_response({});cookie(r,'pk_owner',token);visitor_cookie(req,r);return r
    if op.startswith('owner-'):
        if not owner_auth(req):raise web.HTTPForbidden()
        if op=='owner-logout':
            owner_sessions.pop(req.cookies.get('pk_owner',''),None);r=web.json_response({});r.del_cookie('pk_owner');return r
        audit.snapshot(s,people,answers)
        r=audit.report(req.query,full=op=='owner-xlsx')
        if op=='owner-report':return web.json_response(r)
        if op in ('owner-pdf','owner-xlsx'):
            kind=op.split('-')[1]
            payload=await asyncio.to_thread(report_file,r,kind)
            return web.Response(body=payload,content_type='application/pdf' if kind=='pdf' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="Pikaro-Analytics.'+kind+'"'})
        raise web.HTTPNotFound()
    if op=='image-fail':
        d=await req.json()
        if s and d.get('pin')==s['pin'] and d.get('i')==s['i'] and req.cookies.get('pk_id') in people:
            k=(s['i'],req.cookies.get('pk_id'))
            if k not in image_failures:image_failures.add(k);audit.log(req,'Peserta','gambar gagal',s)
        return web.json_response({})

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
            db.execute('insert into players values(?,?)',(p,name));people[p]=name;names.add(name.casefold());audit.log(req,'Peserta','gabung',s)
        r=web.json_response(dict(pin=s['pin']));cookie(r,'pk_id',p);visitor_cookie(req,r);return r
    if op=='login':
        if req.method!='POST':raise web.HTTPMethodNotAllowed(req.method,['POST'])
        allowed,addr=login_allowed(req)
        if not allowed:
            audit.log(req,'Pemandu','login dibatasi');return web.json_response({'error':'Terlalu banyak percobaan. Coba lagi dalam satu menit.'},status=429,headers={'Retry-After':'60'})
        d=await req.json()
        if not secrets.compare_digest(str(d.get('key','')).encode(),KEY.encode()):
            audit.log(req,'Pemandu','login gagal');await asyncio.sleep(1);raise ValueError('Kata sandi pemandu salah.')
        _login_attempts.pop(addr,None)
        audit.log(req,'Pemandu','login berhasil');r=web.json_response({});cookie(r,'pk_host',COOKIE);visitor_cookie(req,r);return r
    if not auth(req): raise web.HTTPForbidden()
    if op=='info':return web.json_response(dict(quiz=load('draft'),phase=s and s['phase']))
    if op=='command':
        d=await req.json();result=control(d)
        op2=d.get('op')
        if op2 in ('save','new','stop') or s and s['phase']=='final':
            context=s if op2!='save' else dict(created=0,quiz=load('draft'))
            audit.log(req,'Pemandu',{'save':'simpan draf','new':'buat sesi','stop':'akhiri sesi'}.get(op2,'selesai'),context)
        r=web.json_response(result);visitor_cookie(req,r);return r
    if op=='image':
        if req.content_length is not None and req.content_length>MAX:raise web.HTTPRequestEntityTooLarge(max_size=MAX,actual_size=req.content_length)
        async with image_slots:
            raw=await req.read()
            ident,blob,size=await asyncio.to_thread(encode,raw)
            path=images/(ident+'.webp')
            cleanup_images()
            if not path.exists():
                check(sum(x.stat().st_size for x in images.glob('*.webp'))+len(blob)<=100*1024*1024,'Kapasitas gambar penuh.')
                path.write_bytes(blob)
            return web.json_response(dict(image=ident,width=size[0],height=size[1]))

    if op=='upload':
        try:rows=await asyncio.to_thread(read_questions,await req.read())
        except ValueError:raise
        except Exception:raise ValueError('Format Excel tidak sesuai. Gunakan file .xlsx dari Contoh Excel.')
        q=validate(dict(title='Kuis',event='Acara',mode='end',reveal=True,rows=rows));audit.log(req,'Pemandu','impor Excel');return web.json_response(q)
    if op in ('pdf','xlsx','contoh'):
        if op!='contoh':check(s and s['phase']=='final','Sesi belum selesai.')
        ext='pdf' if op=='pdf' else 'xlsx'
        payload=await asyncio.to_thread(export,op,s,board[:],dict(answers),dict(people))
        if op!='contoh':audit.log(req,'Pemandu','unduh '+op,s)
        return web.Response(body=payload,headers={'Content-Disposition':f'attachment; filename="Pikaro-{"Soal" if op=="contoh" else "Hasil"}-{s["pin"] if s and op!="contoh" else "Contoh"}.{ext}"'},content_type='application/pdf' if ext=='pdf' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    raise web.HTTPNotFound()
@web.middleware
async def guard(req,handler):
    if req.host!=url.netloc or (req.method=='POST' or req.path=='/ws') and req.headers.get('Origin')!=BASE:
        raise web.HTTPForbidden(text='Gunakan alamat resmi Pikaro.')
    if req.method=='POST' and req.path!='/api/image' and (req.content_length is None or req.content_length>512*1024):raise web.HTTPRequestEntityTooLarge(max_size=512*1024,actual_size=req.content_length or 0)
    try:r=await handler(req)
    except (ValueError,KeyError,TypeError,AttributeError) as e:
        r=web.json_response(dict(error=str(e) if type(e)==ValueError else 'Data tidak valid.'),status=400)
    if not r.prepared:
        r.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Cache-Control':r.headers.get('Cache-Control','no-store') if req.path.startswith('/live-image/') else 'no-store' if req.path.startswith('/api') or req.path in ('/qr','/','/pemandu','/analitik') else 'private, max-age=120' if req.path.startswith('/gambar/') else 'no-cache',
        'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' "+BASE.replace('http','ws',1)+"; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
    return r
async def files(req):
    name=req.path[1:]
    if name=='qr' and s and req.query.get('pin')==s['pin']:return qr()
    if name.startswith('live-image/'):
        # Capability URL only issued for the currently displayed question.
        # Never cache a draft, a failed request, or an authenticated API.
        m=re.fullmatch(r'live-image/([A-Za-z0-9_-]{32})/(player|stage)\.webp',name)
        if not (m and not req.query_string and s and s['phase'] in ('open','result') and
                s.get('image_token') and secrets.compare_digest(m[1],s['image_token'])):
            raise web.HTTPNotFound(headers={'Cache-Control':'no-store'})
        ident=s['quiz']['rows'][s['i']].get('image')
        if not ident or not (images/(ident+'.webp')).is_file():
            raise web.HTTPNotFound(headers={'Cache-Control':'no-store'})
        # Images already displayed may remain retrievable from edge for at most TTL.
        headers={'Cache-Control':'public, max-age=60, s-maxage=60, must-revalidate',
                 'Content-Type':'image/webp'}
        if m[2]=='player':
            return web.Response(body=participant_image(ident),headers=headers)
        return web.FileResponse(images/(ident+'.webp'),headers=headers)
    if name.startswith('gambar/'):
        ident=name[7:]
        if not valid_id(ident):raise web.HTTPNotFound()
        current=s and s['phase'] in ('open','result') and req.query.get('pin')==s['pin'] and req.query.get('i')==str(s['i']) and s['quiz']['rows'][s['i']].get('image')==ident
        if not auth(req):raise web.HTTPForbidden(headers={'Cache-Control':'no-store'})
        path=images/(ident+'.webp')
        if not path.is_file():raise web.HTTPNotFound()
        return web.FileResponse(path,headers={'Content-Type':'image/webp'})
    if name in ('','pemandu','layar','analitik'):
        r=web.FileResponse(ROOT/'web'/'index.html')
        if req.method=='GET' and name in ('','pemandu'):
            ctx=s if name=='' and s and req.query.get('pin')==s['pin'] else None
            audit.log(req,'Pemandu' if name=='pemandu' else 'Peserta','akses',ctx);visitor_cookie(req,r)
        return r
    if name not in ('index.html','app.js','style.css','musik.mp3','DMSans_400Regular.ttf','DMSans_700Bold.ttf','ikon.svg','owner.js'): raise web.HTTPNotFound()
    return web.FileResponse(ROOT/'web'/name,headers={'Content-Type':'font/ttf'} if name.endswith('.ttf') else None)
async def life(app):
    task=asyncio.create_task(clock());at=asyncio.create_task(audit.loop())
    yield
    task.cancel();at.cancel();audit.flush()
async def shutdown(app):
    await asyncio.gather(*(w.close(code=1001) for w in list(peers)),return_exceptions=True)
app=web.Application(middlewares=[guard],client_max_size=MAX+1)
app.cleanup_ctx.append(life);app.on_shutdown.append(shutdown)
app.router.add_get('/ws',ws)
app.router.add_route('*','/api/{op}',api)
app.router.add_get('/{file:.*}',files)
if __name__=='__main__':
    if os.getenv('PIKARO_PRODUCTION')=='1':
        print(f'Pikaro! v1.1.0 | {BASE}/pemandu',flush=True)
    else:
        print(f'Pikaro! v1.1.0 | {BASE}',flush=True)
    web.run_app(app,host=HOST,port=PORT,backlog=2048,access_log=None)

