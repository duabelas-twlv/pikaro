"""Private, first-party access records. No GPS, participant names or fingerprint."""
import asyncio, sqlite3, time, re, secrets, ipaddress, os
from datetime import datetime, timedelta, timezone
from io import BytesIO
from aiohttp import web
from reports import excel
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
WIB=timezone(timedelta(hours=7))
def stamp(t):return datetime.fromtimestamp(t,WIB).strftime('%d/%m/%Y %H:%M:%S')
def classification(ua):
    u=ua.lower()
    device='Tablet' if 'ipad' in u or ('android' in u and 'mobile' not in u) else 'HP' if any(x in u for x in ('mobile','iphone','android')) else 'Desktop' if any(x in u for x in ('windows','macintosh','linux','x11')) else 'Tidak diketahui'
    os=next((n for x,n in [('android','Android'),('iphone','iOS'),('ipad','iPadOS'),('windows','Windows'),('macintosh','macOS'),('linux','Linux')] if x in u),'Tidak diketahui')
    browser=next((n for x,n in [('edg','Edge'),('opr','Opera'),('firefox','Firefox'),('fxios','Firefox'),('chrome','Chrome'),('crios','Chrome'),('safari','Safari')] if x in u),'Tidak diketahui')
    return device,os,browser
class Analytics:
    def __init__(self,path,trust):
        self.db=sqlite3.connect(path,isolation_level=None)
        self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
        CREATE TABLE IF NOT EXISTS access(ts INTEGER,role TEXT,kind TEXT,bid TEXT,ip TEXT,device TEXT,os TEXT,browser TEXT,country TEXT,region TEXT,city TEXT,source TEXT,sid TEXT,event TEXT,title TEXT);
        CREATE INDEX IF NOT EXISTS access_date ON access(ts);
        CREATE INDEX IF NOT EXISTS access_session ON access(sid,ts);
        CREATE TABLE IF NOT EXISTS sessions(sid TEXT PRIMARY KEY,ts INTEGER,event TEXT,title TEXT,phase TEXT,joined INTEGER,first INTEGER,last INTEGER,complete INTEGER,answers INTEGER,correct INTEGER,questions INTEGER);
        CREATE TABLE IF NOT EXISTS questions(sid TEXT,i INTEGER,text TEXT,joined INTEGER,answered INTEGER,correct INTEGER,avg_ms INTEGER,PRIMARY KEY(sid,i));
        """)
        self.trust=trust; self.pending=[]; self.dropped=0; self.snapshot_errors=0
    def identity(self,req):
        if 'analytics_bid' not in req:
            b=req.cookies.get('pk_visit','')
            req['analytics_bid']=b if re.fullmatch(r'[A-Za-z0-9_-]{32}',b) else secrets.token_urlsafe(24)
        return req['analytics_bid']
    def log(self,req,role,kind,s=None):
        if len(self.pending)>=20000:self.dropped+=1;return
        ip=req.headers.get('CF-Connecting-IP','') if self.trust else ''
        try:ip=str(ipaddress.ip_address(ip))
        except ValueError:
            try:ip=str(ipaddress.ip_address(req.remote or ''))
            except ValueError:ip=''
        def geo(key):
            if not self.trust:return ''
            if os.getenv('PIKARO_SCOPED_GEO')=='1':
                key={'CF-Region':'X-Pikaro-Region','CF-IPCity':'X-Pikaro-City'}.get(key,key)
            return req.headers.get(key,'').strip()[:100]
        q=s['quiz'] if s else {}
        self.pending.append((int(time.time()),role,kind,self.identity(req),ip,*classification(req.headers.get('User-Agent','')[:512]),geo('CF-IPCountry'),geo('CF-Region'),geo('CF-IPCity'),'QR' if req.query.get('src')=='qr' else 'Langsung/tidak diketahui',str(s['created']) if s else '',q.get('event',''),q.get('title','')))
    def flush(self):
        if self.pending:
            self.db.execute('BEGIN')
            try:self.db.executemany('INSERT INTO access VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',self.pending);self.db.execute('COMMIT');self.pending.clear()
            except Exception:self.db.execute('ROLLBACK');raise
    def purge(self):
        t=int(time.time());self.db.execute('DELETE FROM access WHERE ts<?',(t-30*86400,));self.db.execute('DELETE FROM questions WHERE sid IN (SELECT sid FROM sessions WHERE ts<?)',(t-365*86400,));self.db.execute('DELETE FROM sessions WHERE ts<?',(t-365*86400,))
    async def loop(self):
        count=0
        while True:
            try:
                self.flush()
                if count%300==0:self.purge()
            except sqlite3.Error: pass
            count+=1;await asyncio.sleep(2)
    def snapshot(self,s,people,answers):
        if not s:return
        q=s['quiz'];n=len(q['rows']);sid=str(s['created']);joined=len(people)
        done={p:0 for p in people};byq={}
        for (i,p),answer in answers.items():
            if p in done:done[p]+=1
            byq.setdefault(i,[]).append(answer)
        self.db.execute('REPLACE INTO sessions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',(sid,s['created']//1000,q['event'],q['title'],s['phase'],joined,sum(i==0 for i,p in answers),sum(i==n-1 for i,p in answers),sum(x==n for x in done.values()),len(answers),sum(a[2]>0 for a in answers.values()),n))
        for i in range(s['i']+1):
            a=byq.get(i,[])
            self.db.execute('REPLACE INTO questions VALUES (?,?,?,?,?,?,?)',(sid,i+1,q['rows'][i]['text'],joined,len(a),sum(x[2]>0 for x in a),round(sum(x[1] for x in a)/len(a)) if a else None))
    def report(self,query,full=False):
        self.flush();self.purge()
        today=datetime.now(WIB).date()
        try:
            a=datetime.strptime(query.get('from',str(today-timedelta(days=6))),'%Y-%m-%d').replace(tzinfo=WIB)
            b=datetime.strptime(query.get('to',str(today)),'%Y-%m-%d').replace(tzinfo=WIB)+timedelta(days=1)
            if not 0<(b-a).days<=366:raise ValueError()
        except ValueError:raise ValueError('Pilih rentang tanggal 1–366 hari.')
        args=[int(a.timestamp()),int(b.timestamp())];where='ts>=? AND ts<?'
        for k in ['event','title']:
            if query.get(k):where+=' AND '+k+'=?';args.append(query[k][:48])
        def rows(sql,args=args):return [list(x) for x in self.db.execute(sql,args)]
        options=rows('SELECT DISTINCT event,title FROM sessions UNION SELECT DISTINCT event,title FROM access WHERE event!=\'\' ORDER BY 1,2',[])
        groups=rows('SELECT role,kind,count(*),count(DISTINCT bid) FROM access WHERE '+where+' GROUP BY role,kind ORDER BY role,kind')
        daily=rows("SELECT date(ts,'unixepoch','+7 hours'),role,kind,count(*),count(DISTINCT bid) FROM access WHERE "+where+" GROUP BY 1,2,3 ORDER BY 1 DESC,2,3")
        dims={}
        for col in ['device','os','browser','country','region','city','source']:
            dims[col]=rows(f"SELECT role,coalesce(nullif({col},''),'Tidak diketahui'),count(*),count(DISTINCT bid) FROM access WHERE {where} AND kind='akses' GROUP BY role,{col} ORDER BY role,3 DESC")
        sess=rows('SELECT sid,ts,event,title,phase,joined,first,last,complete,answers,correct,questions FROM sessions WHERE '+where+' ORDER BY ts DESC')
        qs=rows('SELECT s.event,s.title,q.sid,q.i,q.text,q.joined,q.answered,q.correct,q.avg_ms FROM questions q JOIN sessions s USING(sid) WHERE '+where.replace('ts','s.ts')+' ORDER BY s.ts DESC,q.i')
        count=rows('SELECT count(*) FROM access WHERE '+where)[0][0]
        if full and count>10000:raise ValueError('Log melebihi 10.000 baris. Persempit periode atau pilih acara/kuis untuk ekspor lengkap.')
        details=rows('SELECT ts,role,kind,event,title,ip,device,os,browser,country,region,city,source FROM access WHERE '+where+' ORDER BY ts DESC,rowid DESC LIMIT '+('10000' if full else '2000'))
        for x in details:
            x[0]=stamp(x[0]);x[9:12]=[v or 'Tidak diketahui' for v in x[9:12]]
        for x in sess:x[1]=stamp(x[1])
        return dict(groups=groups,daily=daily,dims=dims,sessions=sess,questions=qs,details=details,detail_count=count,options=options,from_date=a.date().isoformat(),to_date=(b-timedelta(days=1)).date().isoformat(),dropped=self.dropped,snapshot_errors=self.snapshot_errors)
def tabs(r):
    out=[('Ringkasan',[['Periode',r['from_date']+' – '+r['to_date']],['Log tersedia',r['detail_count']],['Detail diekspor',len(r['details'])],['Log akses mentah','Retensi 30 hari'],['Sesi & soal','Retensi 365 hari'],['Log antrean terlewat (proses ini)',r['dropped']],['Kesalahan snapshot (proses ini)',r['snapshot_errors']]], [42,48]),
    ('Akses',[['Peran','Aktivitas','Jumlah','Browser unik']]+r['groups'],[20,26,16,18]),
    ('Tren harian',[['Tanggal WIB','Peran','Aktivitas','Jumlah','Browser unik']]+r['daily'],[22,20,26,16,18]),
    ('Acara dan kuis',[['ID sesi','Waktu WIB','Acara','Kuis','Status','Gabung','Soal pertama','Soal terakhir','Semua soal','Jawaban','Benar','Jumlah soal']]+r['sessions'],[22,24,30,30,18,12,14,14,14,14,14,14]),
    ('Per soal',[['Acara','Kuis','ID sesi','No','Pertanyaan','Peserta','Menjawab','Benar','Rata-rata ms']]+r['questions'],[28,28,22,8,65,14,14,14,18])]
    for k,v in r['dims'].items():out.append(({'device':'Perangkat','os':'OS','browser':'Browser','country':'Negara','region':'Provinsi','city':'Kota','source':'Sumber'}[k],[['Peran','Kategori','Akses','Browser unik']]+v,[18,32,15,18]))
    out.append(('Log akses',[['Waktu WIB','Peran','Aktivitas','Acara','Kuis','IP','Perangkat','OS','Browser','Negara','Provinsi','Kota','Sumber']]+r['details'],[25,16,22,30,30,44,16,16,17,13,26,26,30]))
    return out
def report_file(r,kind):
    t=tabs(r)
    if kind=='xlsx':return excel(t)
    # Summary PDF; full individual access log belongs in the private Excel export.
    buf=BytesIO();c=Canvas(buf,pagesize=(842,595));c.setTitle('Pikaro! Analytics');c.setAuthor('Kepencet Studio, by Dua Belas (TWLV)')
    page=0
    from reportlab.lib.utils import simpleSplit
    def cell_lines(value,w,font,size):
        text=str(value if value is not None else '—')
        parts=[]
        for word in text.split() or ['']:
            while pdfmetrics.stringWidth(word,font,size)>w-8:
                k=1
                while k<len(word) and pdfmetrics.stringWidth(word[:k+1],font,size)<=w-8:k+=1
                parts.append(word[:k]);word=word[k:]
            parts.append(word)
        return simpleSplit(' '.join(parts),font,size,w-8) or ['']
    def row_layout(row,width,bold=False):
        font='DB' if bold else 'DM';size=9
        lines=[cell_lines(v,w,font,size) for v,w in zip(row,width)]
        return lines, max(map(len,lines))*12+10
    def draw_row(lines,width,y,bold=False):
        x=30;c.setFillColor(HexColor('#123F39'));c.setFont('DB' if bold else 'DM',9)
        for ls,w in zip(lines,width):
            for i,v in enumerate(ls):c.drawString(x+3,y-10-i*12,v)
            x+=w
    def start(title,heads,width):
        nonlocal page
        page+=1;c.setFillColor(HexColor('#123F39'));c.rect(0,530,842,65,fill=1,stroke=0);c.setFillColor(HexColor('#ffffff'));c.setFont('DB',20);c.drawString(30,562,'Pikaro! Analytics | '+title);c.setFont('DM',10);c.drawString(30,542,r['from_date']+' – '+r['to_date']+' (WIB)')
        c.setFillColor(HexColor('#123F39'));c.setFont('DM',9);c.drawString(30,19,'Kepencet Studio, by Dua Belas (TWLV) • v1.1.0 • '+str(page))
        lines,height=row_layout(heads,width,True);draw_row(lines,width,520,True)
        return 520-height
    for name,data,widths in t[:-1]:
        widths=[782*w/sum(widths) for w in widths];y=start(name,data[0],widths)
        for row in data[1:]:
            lines,height=row_layout(row,widths)
            if y-height<40:c.showPage();y=start(name,data[0],widths)
            draw_row(lines,widths,y);y-=height
        c.showPage()
    c.save();return buf.getvalue()
