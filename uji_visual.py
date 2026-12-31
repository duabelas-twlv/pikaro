"""Visual quiz smoke against an isolated loopback instance."""
import asyncio, aiohttp, sys, time, secrets, collections
from PIL import Image
from io import BytesIO
from openpyxl import load_workbook

class BrowserSocket:
    """Continuously receive frames, including control frames while quiz is idle."""
    def __init__(self, ws, participant):
        self.ws=ws
        self.participant=participant
        self.inbox=asyncio.Queue()
        self.pings=0
        self.failure=None
        self.task=asyncio.create_task(self.reader())

    async def reader(self):
        try:
            async for msg in self.ws:
                if msg.type==aiohttp.WSMsgType.PING:
                    await self.ws.pong(msg.data)
                    self.pings+=1
                elif msg.type==aiohttp.WSMsgType.TEXT:
                    self.inbox.put_nowait(msg.json())
                elif msg.type==aiohttp.WSMsgType.ERROR:
                    raise ConnectionError('WebSocket transport error')
                elif msg.type!=aiohttp.WSMsgType.PONG:
                    raise ConnectionError('Unexpected WebSocket frame')
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.failure=type(e).__name__
        finally:
            self.inbox.put_nowait(None)

    @property
    def closed(self):
        return self.ws.closed or self.task.done()
    async def send_json(self,data):
        if self.closed:
            raise ConnectionError(f'Peserta {self.participant}: WS terputus (code={self.ws.close_code}, heartbeat={self.pings}, error={self.failure})')
        await self.ws.send_json(data)
    async def receive_json(self):
        value=await asyncio.wait_for(self.inbox.get(),45)
        if value is None:
            raise ConnectionError(f'Peserta {self.participant}: WS terputus (code={self.ws.close_code}, heartbeat={self.pings}, error={self.failure})')
        return value
    async def close(self):
        try:
            await self.ws.close()
        finally:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)

async def smoke(base,key,owner,n):
    headers={'Origin':base}
    async with aiohttp.ClientSession(headers=headers,connector=aiohttp.TCPConnector(limit=0),cookie_jar=aiohttp.DummyCookieJar(),timeout=aiohttp.ClientTimeout(total=90)) as c:
        async def req(op,d=None,ck=None,expect=200,raw=None):
            kw={'cookies':ck or {}}
            if raw is not None:kw['data']=raw
            elif d is not None:kw['json']=d
            async with c.request('POST' if d is not None or raw is not None else 'GET',base+'/api/'+op,**kw) as r:
                b=await r.read();assert r.status==expect,(op,r.status,b[:300])
                return (await r.json() if r.content_type=='application/json' else b),{k:x.value for k,x in r.cookies.items()}
        _,host=await req('login',{'key':key})
        _,own=await req('owner-login',{'key':owner})
        await req('owner-report',ck=host,expect=403);await req('info',ck=own,expect=403)
        await req('owner-login',{'key':key},expect=400)
        info,_=await req('info',ck=host);assert info['phase'] in (None,'final'), 'Sesi uji harus kosong.'
        async with c.get(base+'/pemandu') as r:assert r.status==200
        async with c.get(base+'/analitik') as r:assert r.status==200
        await req('image',ck=host,raw=b'not image',expect=400);await req('image',ck=own,raw=b'bad',expect=403)
        im=Image.effect_noise((1200,800),90).convert('RGB');b=BytesIO();im.save(b,'JPEG',quality=90)
        img,_=await req('image',ck=host,raw=b.getvalue());ident=img['image']
        async def picture(path,expect):
            async with c.get(base+path) as r:
                raw=await r.read();assert r.status==expect,(r.status,path)
                if expect==200:assert raw[:4]==b'RIFF' and len(raw)<=300000
                return len(raw),r.headers.get('CF-Cache-Status','LOCAL'),r.headers.get('Cache-Control','')
        await picture('/gambar/'+ident,403)
        sample,_=await req('contoh',ck=host);x,_=await req('upload',ck=host,raw=sample);assert x['rows'][1]['kind']=='mixed' and not x['rows'][1]['image']
        title='Uji Visual '+str(n)+' '+secrets.token_hex(4)
        quiz=dict(title=title,event='Simulasi lokal',mode='end',reveal=True,rows=[dict(text='Tebak gambar',opts=['A','B','C','D'],key=0,sec=15,kind='mixed',filename='gambar.jpg',image='')]*3)
        async def cmd(op,**d):return (await req('command',dict(op=op,**d),host))[0]
        await cmd('save',quiz=quiz);await req('command',dict(op='new',quiz=quiz),host,expect=400)
        for row in quiz['rows']:row['image']=ident
        pin=(await cmd('new',quiz=quiz))['pin']
        group=[];sockets=[]
        try:
            await picture('/gambar/'+ident+'?pin='+pin+'&i=0',403)
            await picture('/live-image/'+('A'*32)+'/player.webp',404)
            async def join(j):
                async with c.get(base+'/?pin='+pin+'&src=qr',headers={'User-Agent':'Mozilla/5.0 (Linux; Android 14) Mobile Chrome/120'}) as r:
                    assert r.status==200;ck={k:v.value for k,v in r.cookies.items()}
                _,ck2=await req('join',dict(pin=pin,name=f'Test {j:04}'),ck);ck.update(ck2)
                raw=await c.ws_connect(base+'/ws?role=player&pin='+pin,headers={'Cookie':'; '.join(k+'='+v for k,v in ck.items())},autoping=False)
                w=BrowserSocket(raw,j);sockets.append(w)
                assert (await w.receive_json())['phase']=='lobby';return w,ck
            start=time.perf_counter();group=[]
            for j in range(0,n,100):group+=await asyncio.gather(*(join(i) for i in range(j,min(j+100,n))))
            print('JOIN',len(group),'detik',round(time.perf_counter()-start,2),flush=True)
            # Bound server/client clock skew with a WS round trip. Use upper bound
            # for image deadline and lower bound for safe answer start.
            lower=[];upper=[]
            for _ in range(3):
                t0=time.time();await group[0][0].send_json({'op':'sync','sent':0})
                clock=await group[0][0].receive_json();t1=time.time()
                lower.append(clock['clock']/1000-t1);upper.append((clock['clock']+1)/1000-t0)
            lo,hi=max(lower),min(upper)
            assert lo<=hi,'Jam client/server tidak stabil'
            print('CLOCK SYNC uncertainty',round((hi-lo)*1000,1),'ms',flush=True)
            rev=0;lat=[];imglat=[];previous=None
            for i in range(3):
                command_start=time.perf_counter()
                async def receive_and_fetch(j,w):
                    v=await w.receive_json()
                    assert v['phase']=='open' and 'key' not in v and v['image'].startswith('/live-image/')
                    received=time.perf_counter()
                    # Include real projector original image as an additional request.
                    stage=asyncio.create_task(picture(v['image'].replace('/player.webp','/stage.webp'),200)) if j==0 else None
                    size,cache,cc=await picture(v['image'],200)
                    assert size<=100000 and 'public' in cc
                    finished=time.perf_counter();done=time.time()
                    if stage:
                        fullsize,stage_cache,stage_cc=await stage
                        assert fullsize>0 and 'public' in stage_cc
                        done=max(done,time.time())
                        print('LAYAR',i+1,fullsize,'byte; cache',stage_cache,flush=True)
                    return v,(finished-received)*1000,size,cache,done,(received-command_start)*1000
                # Receivers are armed before host command; no wait-for-all barrier.
                jobs=[asyncio.create_task(receive_and_fetch(j,w)) for j,(w,_) in enumerate(group)]
                await cmd('next',pin=pin,rev=rev);rev+=1
                ims=await asyncio.gather(*jobs);v=ims[0][0]
                assert all(x[0]['image']==v['image'] and x[0]['start']==v['start'] for x in ims)
                assert v['prep']==(10000 if n<=100 else 20000 if n<=500 else 25000)
                if previous:
                    assert previous!=v['image']
                    if base.startswith('http:'):await picture(previous,404)
                previous=v['image']
                if base.startswith('http:'):await picture(v['image']+'?bad=1',404)
                imglat.extend(x[1] for x in ims)
                margin=(v['start']/1000-max(x[4] for x in ims)-hi)*1000
                print('GAMBAR',i+1,n,'x',ims[0][2],'byte; fetch max',round(max(x[1] for x in ims),1),
                      'ms; status terakhir',round(max(x[5] for x in ims),1),'ms; prep',v['prep'],
                      'ms; sisa waktu',round(margin,1),'ms; cache',dict(collections.Counter(x[3] for x in ims)),flush=True)
                if margin<0:raise RuntimeError('Gambar belum lengkap sebelum timer jawaban')
                if base.startswith('https:') and not any(x[3] in ('HIT','REVALIDATED','UPDATING') for x in ims):
                    _,cache,_=await picture(v['image'],200)
                    print('CACHE PROBE',cache,flush=True)
                    if cache not in ('HIT','REVALIDATED','UPDATING'):raise RuntimeError('Tidak ada bukti cache edge; cek aturan Cloudflare')
                await asyncio.sleep(max(0,v['start']/1000-time.time()-lo)+.06)
                async def reply(j,w):
                    if j>=n//2:await asyncio.sleep(.02*(1+j%100))
                    t=time.perf_counter();await w.send_json(dict(pin=pin,i=i,a=0));x=await w.receive_json();assert x.get('ack')==0,x;return 1000*(time.perf_counter()-t)
                lat.extend(await asyncio.gather(*(reply(j,w) for j,(w,_) in enumerate(group))))
                await cmd('close',pin=pin,rev=rev);rev+=1
                states=await asyncio.gather(*(w.receive_json() for w,_ in group));assert all(x['phase']=='result' and sum(x['dist'])==n for x in states)
            await cmd('next',pin=pin,rev=rev)
            assert all(x['phase']=='final' for x in await asyncio.gather(*(w.receive_json() for w,_ in group)))
            print('HEARTBEAT',sum(w.pings for w,_ in group),'PING/PONG; peserta dengan heartbeat',sum(w.pings>0 for w,_ in group),'/',n,flush=True)
            await asyncio.gather(*(w.close() for w,_ in group))
            p95=sorted(lat)[int(len(lat)*.95)-1];p99=sorted(lat)[int(len(lat)*.99)-1]
            print('PERFORMANCE',n,'peserta',len(lat),'jawaban; p95',round(p95,1),'p99',round(p99,1),'ms; gambar p95',round(sorted(imglat)[int(len(imglat)*.95)-1],1),'ms',flush=True)
            for ext in ['pdf','xlsx']:
                b,_=await req(ext,ck=host);assert b.startswith((b'%PDF',b'PK'))
            from urllib.parse import quote_plus
            scope='?event=Simulasi+lokal&title='+quote_plus(title)
            r,_=await req('owner-report'+scope,ck=own)
            session=r['sessions'][0];assert session[5:11]==[n,n,n,n,n*3,n*3],session
            assert [q[6] for q in r['questions'][:3]]==[n,n,n]
            b,_=await req('owner-xlsx'+scope,ck=own);wb=load_workbook(BytesIO(b),read_only=True)
            assert 'Log akses' in wb.sheetnames and 'Acara dan kuis' in wb.sheetnames
            rows=list(wb['Acara dan kuis'].values);assert len(rows)==2 and rows[1][3]==title and rows[1][9]==n*3, 'Ekspor sesi tidak cocok'
            logs=list(wb['Log akses'].values);assert len(logs)-1==r['detail_count'] and all(row[3]=='Simulasi lokal' and row[4]==title for row in logs[1:]),'Log ekspor tidak cocok'
            wb.close();print('OWNER XLSX scoped:',len(logs)-1,'log,',n*3,'jawaban',flush=True)
            b,_=await req('owner-pdf'+scope,ck=own);assert b.startswith(b'%PDF')
            await req('owner-logout',{},own);await req('owner-report',ck=own,expect=403)
            print('RESULT',n,'peserta',len(lat),'jawaban; p95',round(p95,1),'p99',round(p99,1),'ms; gambar p95',round(sorted(imglat)[int(len(imglat)*.95)-1],1),'ms; PDF/XLSX dan akses pemilik OK',flush=True)
            if p95>1000 or p99>2000:raise RuntimeError('Gate latensi jawaban tidak terpenuhi')
            print('LOAD PASS',flush=True)
        finally:
            await asyncio.gather(*(w.close() for w in sockets),return_exceptions=True)
            try:
                async with c.ws_connect(base+'/ws?role=host',headers={'Cookie':'; '.join(k+'='+v for k,v in host.items())}) as w:
                    v=await asyncio.wait_for(w.receive_json(),10)
                    if v.get('pin')==pin and v.get('title')==title and v.get('phase')!='final':
                        await cmd('stop',pin=pin,rev=v['rev'])
                        print('Sesi simulasi ditutup otomatis.',flush=True)
            except Exception as e:print('PERHATIAN: periksa sesi UAT di halaman pemandu:',type(e).__name__,flush=True)
if __name__=='__main__':
    import os,sys,subprocess,socket,tempfile,pathlib,urllib.request
    n=int(sys.argv[1]) if len(sys.argv)>1 else 3
    if not 1<=n<=100:
        sys.exit("Gunakan 1–100 klien untuk smoke test lokal.")
    with tempfile.TemporaryDirectory() as td:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        key=secrets.token_urlsafe(24); owner=secrets.token_urlsafe(24)
        base=f'http://127.0.0.1:{port}'
        env=dict(os.environ,PIKARO_DATA=td,PIKARO_KEY=key,PIKARO_OWNER=owner,PUBLIC_URL=base,BIND='127.0.0.1',PORT=str(port),PIKARO_PRODUCTION='0',PIKARO_SCOPED_GEO='0')
        proc=subprocess.Popen([sys.executable,str(pathlib.Path(__file__).with_name('server.py'))],env=env,stdout=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if proc.poll() is not None:raise RuntimeError('Local server stopped')
                try:
                    urllib.request.urlopen(base+'/analitik',timeout=1).close();break
                except OSError:time.sleep(.1)
            else:raise RuntimeError('Local server not ready')
            asyncio.run(smoke(base,key,owner,n))
        finally:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
