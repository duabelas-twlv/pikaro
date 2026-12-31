from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
from datetime import datetime, timezone, timedelta
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from math import ceil
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

for key,file in [('DM','400Regular'),('DB','700Bold')]:
    pdfmetrics.registerFont(TTFont(key,str(Path(__file__).parent/'web'/f'DMSans_{file}.ttf')))
columns=['Pertanyaan','A','B','C','D','Kunci','Detik']
TYPES={'teks':'text','teks + gambar':'mixed','gambar utama':'image','gambar':'image','text':'text','mixed':'mixed','image':'image'}
def read_questions(raw):
    with ZipFile(BytesIO(raw)) as z:
        if len(z.infolist())>100 or sum(x.file_size for x in z.infolist())>4_000_000:raise ValueError('File Excel terlalu besar.')
        if any(b'<!DOCTYPE' in z.read(x).upper() for x in z.infolist()):raise ValueError('File Excel tidak didukung.')
    book=load_workbook(BytesIO(raw),read_only=True,keep_links=False)
    try:
        ws=book['Soal'] if 'Soal' in book.sheetnames else book.worksheets[0]
        if ws.max_row and ws.max_row>1000:raise ValueError('Maksimal 60 soal; hapus baris tambahan.')
        rows=ws.iter_rows(max_col=10,max_row=1000,values_only=True)
        head=list(next(rows))
        if head[:7]!=columns or head[7:] not in ([None,None,None],['Tipe','Nama file gambar',None]):raise ValueError('Judul kolom tidak sesuai. Gunakan sheet Soal dari Contoh Excel.')
        result=[]
        for i,row in enumerate(rows,2):
            if all(x is None or x=='' for x in row):continue
            def check(ok,msg):
                if not ok:raise ValueError(f'Baris {i}: {msg}')
            check(len(result)<60,'maksimal 60 soal.')
            check(row[9] is None,'hapus kolom tambahan setelah Nama file gambar.')
            check(all(x is not None and str(x).strip() and not str(x).startswith('=') for x in row[:7]),'pertanyaan, A–D, kunci, dan detik wajib diisi; tanpa rumus.')
            check(type(row[6])==int and 5<=row[6]<=120,'Detik harus bilangan bulat 5–120.')
            key=str(row[5]).upper().strip();check(key in ('A','B','C','D'),'Kunci harus A, B, C, atau D.')
            kind=TYPES.get(' '.join(str(row[7] or 'teks').strip().lower().split()))
            check(kind is not None,'Tipe harus Teks, Teks + gambar, atau Gambar utama.')
            filename=str(row[8] or '').strip()
            check(not filename.startswith('=') and len(filename)<=120,'Nama file gambar tidak valid.')
            check(kind!='text' or not filename,'soal Teks tidak boleh memiliki nama gambar.')
            text=str(row[0]).strip();opts=[str(x).strip() for x in row[1:5]]
            check(len(text)<=150 and all(len(x)<=54 for x in opts),'pertanyaan maksimal 150 karakter, pilihan maksimal 54.')
            check(len({x.casefold() for x in opts})==4,'pilihan A–D harus berbeda.')
            result.append(dict(text=text,opts=opts,key='ABCD'.index(key),sec=row[6],kind=kind,filename=filename))
        if not result:raise ValueError('Sheet Soal masih kosong.')
        return result
    finally:book.close()
def template():
    base=excel([('Soal',[columns+['Tipe','Nama file gambar'],['Berapakah 12 × 8?',84,92,96,108,'C',20,'Teks',''],['Tebak negara pada foto!', 'Jepang','Korea','Thailand','Vietnam','A',25,'Teks + gambar','foto.jpg'],['Pilih jawaban yang sesuai gambar.','Merah','Biru','Hijau','Kuning','A',25,'Gambar utama','']],[42,15,15,15,15,10,10,23,29])])
    wb=load_workbook(BytesIO(base));ws=wb['Soal'];ws.auto_filter.ref='A1:I61'
    def valid(col,typ,formula1,formula2=None,prompt=''):
        d=DataValidation(type=typ,formula1=formula1,formula2=formula2,allow_blank=True,showDropDown=False,showErrorMessage=True,showInputMessage=True,errorStyle='stop')
        d.errorTitle='Pilihan tidak valid';d.error=prompt;d.promptTitle='Petunjuk';d.prompt=prompt
        if typ=='whole':d.operator='between'
        ws.add_data_validation(d);d.add(f'{col}2:{col}61')
    valid('H','list','"Teks,Teks + gambar,Gambar utama"',prompt='Pilih salah satu dari daftar.')
    valid('F','list','"A,B,C,D"',prompt='Pilih A, B, C, atau D.')
    valid('G','whole','5','120',prompt='Isi bilangan bulat 5–120 detik.')
    for i in range(2,62):
        ws.row_dimensions[i].height=34
        for j in range(1,10):
            c=ws.cell(i,j)
            c.alignment=Alignment(vertical='center',wrap_text=True)
            c.fill=PatternFill('solid',fgColor='EAF6F0' if i%2==0 else 'FFFFFF')
    guide=wb.create_sheet('Petunjuk')
    rows=[('Kolom / tipe','Cara mengisi'),('Pertanyaan','Wajib, maksimal 150 karakter.'),('A–D','Empat pilihan berbeda, maksimal 54 karakter per pilihan.'),('Kunci','Pilih A, B, C, atau D dari daftar.'),('Detik','Bilangan bulat 5–120.'),('Teks','Tanpa gambar; kosongkan nama file.'),('Teks + gambar','Pertanyaan teks dengan gambar pendukung.'),('Gambar utama','Gambar menjadi fokus soal; tetap isi instruksi singkat.'),('Nama file gambar','Opsional untuk tipe bergambar. Unggah gambar setelah impor; nama file bukan lampiran.'),('Sebelum impor','Ganti/hapus tiga baris contoh. Maksimal 60 soal. Jangan ubah judul kolom. Jangan gunakan rumus.'),('Gambar menyusul','Draf boleh disimpan tanpa gambar; kuis tidak dapat dimulai sampai gambar lengkap.')]
    for row in rows:guide.append(row)
    guide.column_dimensions['A'].width=26;guide.column_dimensions['B'].width=100;guide.freeze_panes='A2'
    for i,row in enumerate(guide,1):
        guide.row_dimensions[i].height=30 if i==1 else 34
        for c in row:
            c.alignment=Alignment(wrap_text=True,vertical='center')
            c.font=Font(name='Calibri',bold=i==1,color='FFFFFF' if i==1 else '103C36')
            c.fill=PatternFill('solid',fgColor='103C36' if i==1 else 'EAF6F0' if i%2==0 else 'FFFFFF')
    buf=BytesIO();wb.save(buf);return buf.getvalue()
def excel(tabs,sponsor=''):
    wb=Workbook();wb.remove(wb.active)
    wb.properties.creator="Kepencet Studio, by Dua Belas (TWLV)"
    wb.properties.title="Pikaro!"
    if sponsor:wb.properties.subject="Powered by "+sponsor
    wb.properties.description="Pikaro! — Kepencet Studio, by Dua Belas (TWLV) | © 2026 Dua Belas (TWLV) | v1.1.0 | TWLV-PIKARO | https://lynk.id/duabelas-twlv"
    for name,rows,widths in tabs:
        ws=wb.create_sheet(name);ws.freeze_panes='A2'
        for i,w in enumerate(widths,1):ws.column_dimensions[get_column_letter(i)].width=w
        for i,row in enumerate(rows,1):
            for j,x in enumerate(row,1):
                cell=ws.cell(i,j,x)
                if isinstance(x,str):cell.data_type='s'
                cell.font=Font(name='Calibri',size=11,color='FFFFFF' if i==1 else '103C36',bold=i==1)
                cell.fill=PatternFill('solid',fgColor='103C36' if i==1 else ('EAF6F0' if i%2==0 else 'FFFFFF'))
                cell.alignment=Alignment(vertical='center',wrap_text=True)
            ws.row_dimensions[i].height=max(25 if i==1 else 22,15*max(ceil(len(str(x or ''))/max(1,widths[j]-2)) for j,x in enumerate(row))+8)
        ws.auto_filter.ref=ws.dimensions
    buf=BytesIO();wb.save(buf);return buf.getvalue()
def export(kind,s,board,answers,people):
    if kind=='contoh':return template()
    q=s['quiz'];rows=q['rows'][:s['i']+1];total=len(people)
    sponsor=q.get('sponsor','');winners=[u for u in board[:q.get('winners',3)] if u['score']>0]
    winner_ranks={u['rank'] for u in winners}
    date=datetime.fromtimestamp(s['created']/1000,timezone(timedelta(hours=7))).strftime('%d/%m/%Y  %H.%M WIB')
    summary=[]
    for i,r in enumerate(rows):
        c=[0]*4
        for p in people:
            a=answers.get((i,p))
            if a:c[a[0]]+=1
        summary.append([i+1,r['text'],'ABCD'[r['key']],*c,total-sum(c),c[r['key']]/total if total else 0])
    rank=[[u[k] for k in ('rank','name','score','correct','done')] for u in board]
    if kind=='xlsx':
        return excel([('Peringkat',[['Peringkat','Nama','Poin','Benar','Dijawab','Pemenang']]+[r+['Ya' if r[0] in winner_ranks else ''] for r in rank],[16,34,15,15,15,16]),
        ('Analisis',[['No.','Soal','Kunci','A','B','C','D','Kosong','Benar (%)']]+[x[:-1]+[round(x[-1]*100,2)] for x in summary],[8,70,12,10,10,10,10,14,16]),
        ('Jawaban',[['Nama','No. soal','Pilihan','Waktu (ms)','Poin']]+[[people[p],i+1,'ABCD'[a],ms,v] for (i,p),(a,ms,v) in answers.items()],[34,14,14,18,12])],sponsor=sponsor)
    buf=BytesIO();c=Canvas(buf,pagesize=(595,842));c.setTitle('Pikaro! • '+q['title']);c.setAuthor('Kepencet Studio, by Dua Belas (TWLV)');c.setSubject('© 2026 Dua Belas (TWLV) | TWLV-PIKARO | v1.1.0 | https://lynk.id/duabelas-twlv')
    pine='#113E37';red='#C61949';teal='#098579';muted='#556D68'
    def rect(x,y,w,h,col,rad=0):
        c.setFillColor(HexColor(col));c.roundRect(x,842-y-h,w,h,rad,fill=1,stroke=0)
    def txt(x,y,t,size=11,col=pine,bold=False,width=508):
        f='DB' if bold else 'DM';t=str(t)
        size=min(size,size*width/max(1,pdfmetrics.stringWidth(t,f,size)))
        c.setFillColor(HexColor(col));c.setFont(f,size);c.drawString(x,842-y,t)
    def page(title):
        if c.getPageNumber()>1 or c.getCurrentPageContent():c.showPage()
        rect(0,0,595,8,red);txt(40,50,'Pikaro!',25,red,True)
        txt(389,47,date,11,muted);txt(40,95,title,24,pine,True)
        txt(40,807,'Pikaro! — Kepencet Studio, by Dua Belas (TWLV)',10,muted,width=440);txt(40,822,q['event']+('  •  Powered by '+sponsor if sponsor else ''),9,muted,width=440);txt(523,811,c.getPageNumber(),10)
    page('Hasil kuis');txt(40,129,q['title'],19,pine,True);txt(40,151,q['event'],13,muted)
    complete=sum(u['done']==len(q['rows']) for u in board)
    for j,(v,label) in enumerate([(total,'Peserta'),(complete,'Menjawab semua soal'),(str(len(rows))+' / '+str(len(q['rows'])),'Soal ditampilkan')]):
        x=40+174*j;rect(x,177,163,86,'#EAF6F0',10);txt(x+13,218,v,26,pine,True);txt(x+13,244,label,11)
    txt(40,310,'Pemenang',18,pine,True)
    if not winners:txt(40,352,'Belum ada peserta yang meraih poin.')
    for i,u in enumerate(winners):
        color='#FFFFFF' if not i else pine
        if len(winners)<=3:
            y=330+i*56;rect(40,y,512,48,pine if not i else '#F5F5EE',8)
            txt(56,y+31,i+1,16,color,True);txt(100,y+31,u['name'],16,color,True,290);txt(430,y+31,str(u['score'])+' poin',14,color,True,width=106)
        else:
            # Two columns, in reading order. Five rows fit without moving analysis.
            x=40+(i%2)*260;y=330+(i//2)*41
            rect(x,y,252,36,pine if not i else '#F5F5EE',6)
            txt(x+9,y+15,i+1,12,color,True,width=22)
            txt(x+34,y+15,u['name'],12,color,True,width=207)
            txt(x+34,y+29,str(u['score'])+' poin',10,color,width=207)
    if summary and total and len(set(x[-1] for x in summary))==1:
        txt(40,556,'Persentase jawaban benar',14,teal,True)
        txt(40,589,('Semua soal' if len(summary)>1 else 'Soal pertama')+f' dijawab benar oleh {summary[0][-1]:.1%} peserta.'.replace('.',',').rstrip(',')+'.',13)
    elif summary and total:
        for j,(label,fn) in enumerate([('Paling banyak dijawab benar',max),('Paling sedikit dijawab benar',min)]):
            x=fn(summary,key=lambda v:v[-1]);y=555+j*92;txt(40,y,label,13,teal,True);txt(470,y,f'{x[-1]:.1%}'.replace('.',','),14,red,True)
            for k in range(3):txt(40,y+20+15*k,x[1][k*63:(k+1)*63],11)
    txt(40,764,'Persentase dihitung dari seluruh peserta. Jika sama, ditampilkan soal pertama.',10,muted)
    for i,row in enumerate(summary):
        if i%8==0:page('Jawaban per soal')
        y=130+(i%8)*82
        txt(40,y,row[0],12,red,True)
        for k in range(3):txt(68,y+k*14,row[1][k*64:(k+1)*64],11,pine,True,478)
        txt(68,y+46,f'Kunci {row[2]}     A {row[3]}     B {row[4]}     C {row[5]}     D {row[6]}     Kosong {row[7]}',10,muted,width=370)
        txt(466,y+46,f'{row[8]:.1%} benar'.replace('.',','),10,teal,True);rect(68,y+56,480,4,'#E5EDE9');rect(68,y+56,480*row[8],4,teal)
    for i,row in enumerate(rank):
        if i%26==0:
            page('Peringkat peserta');rect(40,113,515,29,pine,4)
            for x,h in zip([49,115,324,400,475],['Urutan','Nama','Poin','Benar','Dijawab']):txt(x,132,h,10,'#FFFFFF',True)
        y=161+i%26*24
        if i%2==0:rect(40,y-16,515,23,'#F2F7F5')
        for x,t in zip([49,115,324,400,475],row):txt(x,y,t,11,width=200)
    c.save();return buf.getvalue()
