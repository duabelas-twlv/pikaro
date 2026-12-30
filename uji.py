"""Run locally on a disposable port and temporary database only."""
import asyncio, os, sys, secrets, subprocess, tempfile, time, socket, math, json
from pathlib import Path
import aiohttp
N=int(sys.argv[1]) if len(sys.argv)>1 else 1000
async def test():
    with tempfile.TemporaryDirectory() as temp:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        base=f'http://127.0.0.1:{port}'; key=secrets.token_hex(12)
        proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name('server.py'))],env=dict(os.environ,PORT=str(port),PIKARO_DATA=temp,PIKARO_KEY=key,PUBLIC_URL=base,BIND='127.0.0.1'),stdout=subprocess.DEVNULL)
        try:
            async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=0),headers={'Origin':base},cookie_jar=aiohttp.DummyCookieJar()) as c:
                for _ in range(100):
                    try:
                        async with c.get(base) as r:assert r.status==200
                        break
                    except aiohttp.ClientError:await asyncio.sleep(.1)
                async def post(op,d,ck={}):
                    async with c.post(base+'/api/'+op,json=d,cookies=ck) as r:
                        b=await r.json();assert r.status==200,b
                        return b,{k:x.value for k,x in r.cookies.items()}
                _,host=await post('login',{'key':key})
                async def cmd(**d):return (await post('command',d,host))[0]
                quiz=dict(title='Uji Pikaro',event='Simulasi lokal',mode='each',reveal=True,rows=[dict(text='Dua tambah dua?',opts=['4','3','2','1'],key=0,sec=10)]*3)
                pin=(await cmd(op='new',quiz=quiz))['pin']
                url=base+'/ws?role=player&pin='+pin
                async def join(j):
                    _,ck=await post('join',dict(pin=pin,name=f'Peserta {j:04}'))
                    w=await c.ws_connect(url,headers={'Cookie':'pk_id='+ck['pk_id']})
                    assert (await w.receive_json())['phase']=='lobby'
                    return w,ck
                group=[];start=time.perf_counter()
                for i in range(0,N,100):group.extend(await asyncio.gather(*(join(j) for j in range(i,min(N,i+100)))))
                print(N,'koneksi dalam',round(time.perf_counter()-start,2),'detik',flush=True)
                rev=0;lat=[]
                for i in range(3):
                    await cmd(op='next',rev=rev,pin=pin);rev+=1
                    v=await asyncio.gather(*(w.receive_json() for w,_ in group))
                    assert all(x['phase']=='open' and 'key' not in x and 'board' not in x for x in v)
                    await asyncio.sleep(max(0,(v[0]['start']/1000)-time.time())+.05)
                    async def reply(j,w):
                        d=dict(pin=pin,i=i,a=j%4);a=time.perf_counter()
                        await w.send_json(d);resp=await w.receive_json()
                        assert resp['ack']==j%4,resp
                        return round(1000*(time.perf_counter()-a),2)
                    lat+=await asyncio.gather(*(reply(j,w) for j,(w,_) in enumerate(group)))
                    w,ck=group[0];await w.send_json(dict(pin=pin,i=i,a=3));assert (await w.receive_json())['ack']==0
                    await w.close();w=await c.ws_connect(url,headers={'Cookie':'pk_id='+ck['pk_id']});group[0]=w,ck
                    assert (await w.receive_json())['choice']==0
                    if i==2:await asyncio.sleep(max(0,v[0]['end']/1000-time.time())+.3)
                    else:await cmd(op='close',rev=rev,pin=pin)
                    rev+=1
                    v=await asyncio.gather(*(w.receive_json() for w,_ in group))
                    assert all(x['phase']=='result' and sum(x['dist'])==N and x['dist'][0]==math.ceil(N/4) for x in v)
                    await w.send_json(dict(pin=pin,i=i,a=0));assert 'error' in await w.receive_json()
                    await cmd(op='rank',rev=rev,pin=pin);rev+=1
                    v=await asyncio.gather(*(w.receive_json() for w,_ in group))
                    assert all(x['me']['done']==i+1 and x['me']['correct']==(i+1 if j%4==0 else 0) for j,x in enumerate(v))
                await cmd(op='next',rev=rev,pin=pin)
                v=await asyncio.gather(*(w.receive_json() for w,_ in group))
                assert all(x['phase']=='final' for x in v)
                lat.sort();print('Jawaban',len(lat),'p50 / p95 / p99 / maks (ms)',*[lat[math.ceil(len(lat)*x)-1] for x in (.5,.95,.99,1)])
                for ext in ['pdf','xlsx']:
                    async with c.get(base+'/api/'+ext,cookies=host) as r:
                        b=await r.read();assert r.status==200 and b.startswith((b'%PDF',b'PK'))
                        if os.getenv('TEST_OUT'):Path(os.environ['TEST_OUT'],'test.'+ext).write_bytes(b)
                await asyncio.gather(*(w.close() for w,_ in group))
                print('LULUS')
        finally:proc.terminate();proc.wait(10)
asyncio.run(asyncio.wait_for(test(),120))
