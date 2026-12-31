'use strict';
const $=q=>document.querySelector(q), main=$('main'), header=$('header'), params=new URLSearchParams(location.search);
let pin=params.get('pin')||'',role=location.pathname==='/analitik'?'owner':location.pathname==='/pemandu'?'host':location.pathname==='/layar'?'stage':'player';
const demo=!!window.pikaroDemo, esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),fmt=n=>Number(n).toLocaleString('id-ID'),pinText=p=>p.slice(0,3)+' '+p.slice(3);
const paths={
arrow:'M4 12h16m-7-7 7 7-7 7',play:'M6 3v18l14-9z',people:'M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 4q6 3 0 7m1 4q5 1 5 6',
timer:'M20 14a8 8 0 1 1-16 0 8 8 0 1 1 16 0M9 2h6m-3 8v4l3 1m3-7 2-2',check:'M4 12l5 5L20 6',close:'M6 6l12 12M18 6 6 18',plus:'M12 4v16M4 12h16',save:'M5 3h12l4 4v14H3V3zm2 0v6h9V3M7 21v-8h10v8',
qr:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h4m-7 3h3m4-6v1m0 6h-.1',download:'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5',upload:'M12 15V3m-5 5 5-5 5 5M3 16v5h18v-5',screen:'M2 4h20v13H2zM8 21h8m-4-4v4',full:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
sound:'M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8m3-11q7 7 0 14',mute:'M3 9h4l5-5v16l-5-5H3zM16 9l6 6m0-6-6 6',trophy:'M6 3h12v6a6 6 0 0 1-12 0zM6 5H2q0 7 5 7m11-7h4q0 7-5 7m-6 3v5m-5 1h10',rank:'M3 20v-8h6v8zm6 0V4h6v16zm6 0V9h6v11z',lock:'M4 10h16v11H4zM8 10V7a4 4 0 0 1 8 0v3'};
const icon=k=>'<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>';
const logo='<div class="brand"><svg viewBox="0 0 40 40"><path d="M19 2H37L24 17H37L8 39L15 23H2Z" fill="#c51548"/><path d="M6 6H14L8 13H0Z" fill="#f3ad1c"/></svg><b>Pikaro<i>!</i></b></div>';
const mascot='<svg class="mascot" viewBox="0 0 240 190" aria-hidden="true"><defs><linearGradient id="face" x2=".4" y2="1"><stop stop-color="#ffdf70"/><stop offset="1" stop-color="#ffb42d"/></linearGradient></defs><g stroke-linecap="round" stroke-width="4" fill="none"><path stroke="#087b72" d="M49 56l-18-6m27-5L46 29m147 104 18 7m-23 5 13 14"/><path stroke="#eb7040" d="M199 68l15-8m-18-4 9-13M41 112l-17 6"/></g><g fill="#c51548"><path d="M33 75q2 15 14 16-12 2-14 17-3-15-15-17 13-2 15-16M183 10q2 13 13 14-11 2-13 14-2-12-13-14 11-1 13-14"/><circle cx="211" cy="97" r="5"/></g><g transform="rotate(-9 120 96)"><path id="zap" d="M122 14Q126 9 135 9H168Q182 9 175 23L147 70H177Q195 70 185 84L99 171Q87 182 89 164L100 112H62Q45 112 55 98Z" fill="#ef7831" stroke="#123c34" stroke-width="5" stroke-linejoin="round" transform="translate(4 7)"/><use href="#zap" x="-5" y="-8" style="display:none"/><path d="M122 14Q126 9 135 9H168Q182 9 175 23L147 70H177Q195 70 185 84L99 171Q87 182 89 164L100 112H62Q45 112 55 98Z" fill="url(#face)" stroke="#123c34" stroke-width="5"/><path d="M118 31l6-8q3-5 11-5h21" stroke="#fff3ad" stroke-width="5" fill="none" stroke-linecap="round"/><g class="blink" fill="#103e37"><ellipse cx="103" cy="77" rx="5.5" ry="10"/><ellipse cx="133" cy="77" rx="5.5" ry="10"/></g><path d="M107 93q11 13 21 0" stroke="#123c34" fill="none" stroke-width="4" stroke-linecap="round"/><path d="M86 89h8m46 0h8" stroke="#f47251" stroke-width="6" stroke-linecap="round"/></g></svg>';
$('#art').innerHTML='<svg viewBox="0 0 1440 900" preserveAspectRatio="none"><g fill="none" stroke-width="12">'+['#0d7465','#12a198','#ffbd40','#f38746','#c51548'].map((c,i)=>'<path stroke="'+c+'" transform="translate('+(-i*18)+' '+(-i*18)+')" d="M-100 362H-35Q155 362 155 160V-100"/><path stroke="'+c+'" transform="translate('+(i*18)+' '+(i*18)+')" d="M1540 548H1460Q1265 548 1265 738V1000"/>').join('')+'</g></svg>';
if(!/^\d{6}$/.test(pin))pin='';
const examples=[
{text:'Kalau kamu menyalip pelari di posisi kedua, sekarang kamu di posisi berapa?',opts:['Pertama','Kedua','Ketiga','Keempat'],key:1,sec:20},
{text:'Ada berapa bulan dalam setahun yang punya setidaknya 28 hari?',opts:['1 bulan','2 bulan','11 bulan','12 bulan'],key:3,sec:15},
{text:'Urutan angkanya 2, 6, 12, 20, 30. Angka berikutnya berapa?',opts:['42','38','40','44'],key:0,sec:20}];
let v={},socket,offset=0,waiting=false,toastId,sound=false,ac,lastTick,quiz,editing=false,active=false;
const music=new Audio();music.preload='none';if(demo||role==='stage')music.src=window.demoMusic||'/musik.mp3';music.loop=true;music.volume=.28;
function toast(t){let el=$('#toast');el.hidden=false;el.textContent=t;clearTimeout(toastId);toastId=setTimeout(()=>el.hidden=true,4400)}
function credit(s=''){let el=$('#event-credit');el.hidden=!s;el.textContent=s?'Powered by '+s:''}
function head(t='',s=''){credit(s);document.body.className=role;header.innerHTML=logo+(t?'<div class="tag">'+esc(t)+'</div>':'')}
function show(html){main.innerHTML='<div class="enter">'+html+'</div>'}
function btn(cmd,label,k='arrow',cls='primary'){return '<button type="button" class="'+cls+'" data-do="'+cmd+'">'+icon(k)+label+'</button>'}
async function api(op,d){
 const r=await fetch('/api/'+op,d?{method:'POST',headers:{'Content-Type':d instanceof File?'application/octet-stream':'application/json'},body:d instanceof File?d:JSON.stringify(d)}:{});
 if(r.status===403)throw Error(role==='owner'?'Masuk lagi sebagai pemilik.':'Masuk lagi lewat halaman pemandu.');
 if(!r.ok&&r.status!==400&&r.status!==429)throw Error('Permintaan gagal. Periksa koneksi dan ukuran berkas.');
 const x=await r.json();if(x.error)throw Error(x.error);return x
}
function entry(login=false){
 head(login?'Pemandu':'');
 show('<form id="entry" class="entry">'+mascot+'<h1>'+(login?'Masuk sebagai pemandu':pin?'Siap bermain?':'Ikut kuis')+'</h1><p>'+(login?'Masukkan kata sandi untuk membuat kuis.':pin?'Pilih nama yang akan muncul di papan peringkat.':'Masukkan PIN yang ada di layar utama.')+'</p>'+
 (login?'<input aria-label="Kata sandi pemandu" name="key" type="password" autocomplete="current-password" placeholder="Kata sandi pemandu" required>':(pin?'<b>PIN &nbsp; '+esc(pinText(pin))+'</b>':'<input aria-label="PIN kuis" name="pin" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required placeholder="PIN 6 angka">')+'<input name="name" aria-label="Nama panggilan" required maxlength="20" autocomplete="off" placeholder="Nama panggilan">')+
 '<button class="primary">'+(login?'Masuk':'Gabung')+icon('arrow')+'</button>'+(!login&&pin?'<a href="/">Ganti PIN</a>':'')+'<small>Aktivitas akses, IP, lokasi perkiraan dan jenis perangkat dicatat untuk keamanan serta statistik. Tanpa GPS.</small></form>');
 $('#entry').onsubmit=async e=>{e.preventDefault();let f=e.currentTarget;const d=Object.fromEntries(new FormData(f));f.querySelector('button').disabled=true;
 try{if(login){await api('login',d);await hostHome()}else{pin=(await api('join',{...d,pin:pin||d.pin})).pin;history.replaceState(null,'','/?pin='+pin+'&main=1');connect()}}
 catch(err){toast(err.message);f.querySelector('button').disabled=false}}
}
function connect(){
 if(socket){clearInterval(socket.syncTimer);socket.onclose=null;socket.close()}
 let w=socket=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws?role='+role+'&pin='+encodeURIComponent(pin));
 const sync=()=>{if(w.readyState===1)w.send(JSON.stringify({op:'sync',sent:Date.now()}))};
 const h=w.syncTimer=setInterval(sync,15000);
 w.onopen=()=>{$('#offline').hidden=true;sync()};
 w.onclose=()=>{clearInterval(h);$('#offline').hidden=false;setTimeout(()=>{if(w===socket)connect()},900+Math.random()*1600)};
 w.onmessage=e=>{
 if(w!==socket)return;let x=JSON.parse(e.data);
 if(x.clock){offset=x.clock-(Date.now()+x.sent)/2;return}
 if(x.error){waiting=false;toast(x.error);if(v.phase==='open')play();return}
 if(x.ack!=null){if(v.phase==='open'&&v.i===x.i){v.choice=x.ack;waiting=false;play()}return}
 if(!x.phase){Object.assign(v,x);counts();return}
 if(x.phase==='expired'){w.onclose=null;clearInterval(h);w.close();music.pause();head();show('<div class="entry">'+mascot+'<h2>Sesi tidak ditemukan</h2><a class="btn primary" href="/">Masukkan PIN lagi</a></div>');return}
 if(!v.phase||Math.abs(Date.now()+offset-x.now)>1800)offset=x.now-Date.now();
 v=x;pin=v.pin;waiting=false;lastTick=null;render();
 }
}
function counts(){for(let k of ['total','answered','imageFailures'])document.querySelectorAll('.'+k).forEach(el=>el.textContent=fmt(v[k]||0))}
function audioUpdate(){if(sound&&['lobby','final'].includes(v.phase))music.play().catch(()=>toast('Ketuk tombol suara untuk mengaktifkan musik.'));else music.pause()}
function fx(freq,length=.12){
 if(!sound||!ac)return;
 let o=ac.createOscillator(),g=ac.createGain();o.connect(g);g.connect(ac.destination);o.frequency.value=freq;o.frequency.exponentialRampToValueAtTime(freq*.64,ac.currentTime+length);g.gain.value=.11;g.gain.exponentialRampToValueAtTime(.0001,ac.currentTime+length);o.start();o.stop(ac.currentTime+length)
}
function stageTools(){
 $('aside').innerHTML='<div class="tools '+(v.phase==='lobby'?'ready':'')+'">'+btn('audio',sound?'Matikan suara':'Aktifkan suara',sound?'sound':'mute','small')+btn('full','Layar penuh','full','small')+'</div>'
}
function render(){
 if(role==='host'){controller();return}
 head(role==='stage'?v.event:v.name,v.sponsor);if(role==='stage'&&!demo)stageTools();
 audioUpdate();
 if(v.phase==='lobby'){
  if(role==='stage')show('<div class="lobby"><div><h1>Yuk, ikut<br>kuis<span class="red">!</span></h1><p>Buka <b>'+esc(v.base.replace(/^https?:\/\//,''))+'</b><br>lalu masukkan PIN</p><div class="pin">'+pinText(pin)+'</div><div class="joincount">'+icon('people')+'<span class="total">'+fmt(v.total)+'</span> peserta bergabung</div></div><div class="qr">'+mascot+'<img alt="Kode QR untuk bergabung" src="/qr?pin='+pin+'">'+icon('qr')+' &nbsp;Pindai untuk ikut</div></div>');
  else show('<div class="entry">'+mascot+'<h1>Hai, '+esc(v.name)+'!</h1><h3>'+esc(v.title)+'</h3><p>Kamu sudah bergabung. Tunggu pemandu memulai kuis, ya.</p><small>Jawaban benar dapat 500–1.000 poin.<br>Makin cepat, makin tinggi skormu.</small></div>')
 }else if(v.phase==='open'&&v.start>Date.now()+offset){if(v.image){const pre=new Image();pre.src=v.image;}show('<div class="center"><h2>'+(v.image?'Menyiapkan gambar…':'Bersiap!')+'</h2><div class="count">'+Math.max(1,Math.ceil((v.start-Date.now()-offset)/1000))+'</div></div>');tick()}
 else if(['open','result'].includes(v.phase)){play();if(v.phase==='result')fx(740,.28)}
 else if(v.phase==='rank')ranks();else if(v.phase==='final')podium()
}


function play(){
 let result=v.phase==='result',player=role==='player',can=player&&!result&&v.choice==null&&!waiting,has=result&&v.key!=null;
 let feedback=result?(has?(player?(v.choice==null?'Waktu habis.':v.gain?'Benar! +'+fmt(v.gain)+' poin':'Belum tepat. Jawabannya '+ 'ABCD'[v.key]+'.'):'Jawaban benar '+ 'ABCD'[v.key]+' · '+esc(v.opts[v.key])):'Waktu habis.'):player?(waiting?'Mengirim jawaban…':v.choice==null?'Pilih satu jawaban.':'Jawaban '+ 'ABCD'[v.choice]+' sudah masuk.'):icon('people')+' <span class="answered">'+fmt(v.answered)+'</span> dari '+fmt(v.total)+' peserta sudah menjawab';
 let long=!!v.image||v.text.length>78||v.opts.some(a=>a.length>25);
 main.innerHTML='<div class="play '+(long?'long':'')+'"><div class="spread"><b>Soal '+(v.i+1)+' dari '+v.n+'</b>'+(result?'<b>Hasil jawaban</b>':'<span class="timer">'+icon('timer')+' <span id="sec"></span></span>')+'</div>'+(result?'':'<div class="bar"><i></i></div>')+'<h1>'+esc(v.text)+'</h1>'+(v.image?'<div class="visual-question"><img id="question-image" alt="Gambar soal" src="'+esc(v.image)+'"><p id="image-status" hidden></p></div>':'')+'<div class="answers">'+v.opts.map((o,i)=>{
 let pc=has&&v.total?Math.round(100*v.dist[i]/v.total):0;
 let tag=player&&!result?'button':'div',isKey=has&&i===v.key,selected=player&&v.choice===i;
 return '<'+tag+' class="ans c'+i+(isKey?' correct':selected?' chosen':has||player&&v.choice!=null?' dim':'')+'" '+(tag==='button'?'data-a="'+i+'" '+(can?'':'disabled'):'')+'><b>'+(isKey?icon('check'):'ABCD'[i])+'</b><span>'+esc(o)+'</span>'+(has?'<span class="percent">'+pc+'%</span><i style="width:'+pc+'%"></i>':'')+'</'+tag+'>'
 }).join('')+'</div><div class="feedback" aria-live="polite">'+feedback+'</div>'+(result&&has&&!player?'<small class="center">Persentase dari seluruh peserta</small>':'')+'</div>';
 if(v.image){
 const im=$('#question-image'),status=$('#image-status');
 const enable=()=>{status.hidden=true;if(can&&Date.now()+offset<v.end)document.querySelectorAll('[data-a]').forEach(b=>b.disabled=false)};
 const fail=()=>{status.hidden=false;status.textContent='Gambar gagal dimuat. Ketuk pesan ini untuk mencoba lagi.';status.onclick=()=>{im.src=v.image};status.style.cursor='pointer';if(player&&!result){document.querySelectorAll('[data-a]').forEach(b=>b.disabled=true);api('image-fail',{pin,i:v.i}).catch(()=>{})}};
 if(player&&!result&&!im.complete)document.querySelectorAll('[data-a]').forEach(b=>b.disabled=true);
 im.onload=enable;im.onerror=fail;
 if(im.complete){if(im.naturalWidth)enable();else fail()}
 im.onclick=()=>{if(!im.naturalWidth){im.src=v.image;return}if(im.requestFullscreen)im.requestFullscreen().catch(()=>{})}
 }
 if(!result)tick()
}
function tick(){
 if(v.phase!=='open')return;
 const t=Date.now()+offset,cd=$('.count');
 if(cd){
  if(t>=v.start){fx(880,.25);play();return}
  let n=Math.ceil((v.start-t)/1000);if(lastTick!==n){cd.textContent=n;lastTick=n;fx(480)}
 }
 let sec=$('#sec');if(!sec)return;
 if(role==='host'&&t<v.start){sec.textContent='Persiapan '+Math.ceil((v.start-t)/1000)+' dtk';return}
 let left=Math.max(0,v.end-t),n=Math.ceil(left/1000);
 if(n!==lastTick&&n<=5)fx(490);lastTick=n;sec.textContent=n+' dtk';
 if($('.bar i'))$('.bar i').style.transform='scaleX('+Math.min(1,left/(v.end-v.start))+')';
 if(!left)document.querySelectorAll('[data-a]').forEach(b=>b.disabled=true)
}
setInterval(tick,100);
function ranks(){
 show('<div class="rank"><h1 class="center">Peringkat sementara</h1><p class="center">Setelah soal '+(v.i+1)+'</p>'+v.board.map((x,i)=>'<div class="rankrow" style="animation-delay:'+i*.09+'s"><b>'+x.rank+'</b>'+esc(x.name)+'<strong>'+fmt(x.score)+'</strong></div>').join('')+personal()+'</div>')
}
function personal(){return v.me?'<p class="center">Peringkatmu <b>'+v.me.rank+' dari '+fmt(v.total)+'</b> · '+fmt(v.me.score)+' poin</p>':''}
function podium(){
 const board=v.board||[],extra=board.slice(3),list=board.length>1?[1,0,2]:[0];
 const podium=board.length?'<div class="pods">'+list.filter(i=>board[i]).map(i=>{let x=board[i];return '<div class="pod p'+(i+1)+'" style="animation-delay:'+(Math.min(board.length,3)-i-1)*.72+'s">'+(i===0?icon('trophy'):'')+'<span class="winner-name">'+esc(x.name)+'</span><p>'+fmt(x.score)+' poin</p><strong>'+(i+1)+'</strong></div>'}).join('')+'</div>':'<p>Belum ada yang mendapat poin.</p>';
 const more=extra.length?'<div class="winner-list" aria-label="Pemenang lainnya">'+extra.map((x,i)=>'<div class="winner-row" style="animation-delay:'+(1.2+i*.09)+'s"><b>'+x.rank+'</b><span>'+esc(x.name)+'</span><strong>'+fmt(x.score)+'</strong></div>').join('')+'</div>':'';
 show('<div class="podium '+(extra.length?'with-list':'')+'"><h1>'+(board.length?(board.length>1?'Selamat, para juara!':'Selamat, juara!'):'Kuis selesai!')+'</h1><p>'+esc(v.title)+'</p><div class="winner-layout">'+podium+more+'</div>'+(board.length>0&&board.length<(v.winners??3)?'<small>'+board.length+' peserta meraih poin dan masuk daftar pemenang.</small>':'')+personal()+'</div>');
 if(v.board.length){
 fx(960,.35);let conf=document.createElement('div');conf.className='conf';conf.innerHTML=Array.from({length:78},(_,i)=>'<i style="left:'+Math.random()*100+'%;animation-delay:'+(1+Math.random()*2)+'s;background:'+['#c51548','#088489','#f89a48','#ffd14c'][i%4]+'"></i>').join('');document.body.appendChild(conf);setTimeout(()=>conf.remove(),7100)
 }
}
async function hostHome(){
 let x;try{x=await api('info')}catch{entry(true);return}
 quiz=x.quiz||{winners:3,sponsor:'',title:'Adu Cepat',event:'Temu Tim',mode:'end',reveal:true,rows:structuredClone(examples)};
 if(!x.phase)editor();else connect()
}
function editor(){
 editing=true;head('Pemandu');
 let input=(key,label,max)=>'<label>'+label+'<input name="'+key+'" maxlength="'+max+'" required value="'+esc(quiz[key])+'"></label>';
 show('<div class="spread editTop"><h1>Siapkan kuis<span class="red">.</span></h1><div class="tools"><a class="btn small" href="/api/contoh">'+icon('download')+'Contoh Excel</a>'+btn('import','Impor Excel','upload','small')+'<input hidden id="file" type="file" accept=".xlsx"></div></div><form id="builder" class="editor"><section class="stack"><div id="rows" class="stack"></div>'+btn('add','Tambah soal','plus','')+'</section><div class="settings box stack"><h2>Pengaturan</h2>'+input('event','Nama acara',48)+input('title','Judul kuis',48)+'<label>Powered by (opsional)<input name="sponsor" maxlength="60" placeholder="Tim Acara" value="'+esc(quiz.sponsor||'')+'"></label><label>Jumlah pemenang<select name="winners"><option value="1">1 pemenang</option><option value="3">3 pemenang</option><option value="5">5 pemenang</option><option value="10">10 pemenang</option></select></label><label>Tampilkan peringkat<select name="mode"><option value="end">Hanya di akhir</option><option value="each">Setelah setiap soal</option><option value="manual">Saat saya pilih</option></select></label><label class="row"><input type="checkbox" name="reveal" '+(quiz.reveal?'checked':'')+'>Bahas jawaban tiap soal</label><small>Jawaban benar bernilai 500–1.000 poin, tergantung kecepatan.</small><div class="divider stack">'+btn('save','Simpan kuis','save','')+'<button class="primary">'+icon('play')+'Buka ruang tunggu</button>'+(v.phase==='final'?btn('back','Hasil terakhir','rank','ghost'):'')+'</div></div></form>');
 $('[name=mode]').value=quiz.mode;$('[name=winners]').value=String(quiz.winners??3);drawRows();
 $('#builder').onsubmit=e=>{e.preventDefault();action('new')};
 $('#file').onchange=async e=>{let f=e.target.files[0];if(!f)return;
 try{let x=await api('upload',f);if(confirm('Ganti daftar soal dengan '+x.rows.length+' soal dari Excel?')){collect();quiz.rows=x.rows;drawRows()}}catch(e){toast(e.message)}e.target.value=''}
}
function drawRows(){
 $('#rows').innerHTML=quiz.rows.map((r,i)=>'<div class="box question stack"><div class="spread"><h3>Soal '+(i+1)+'</h3><div class="row"><input aria-label="Durasi soal '+(i+1)+' dalam detik" style="width:80px;margin:0" type="number" min="5" max="120" required value="'+r.sec+'">detik'+(quiz.rows.length>1?btn('del'+i,'Hapus','close','ghost red'):'')+'</div></div><input aria-label="Pertanyaan '+(i+1)+'" name="text" maxlength="150" required placeholder="Tulis pertanyaan…" value="'+esc(r.text)+ '">'+imageEditor(r,i)+'<div class="options">'+r.opts.map((o,j)=>'<label class="row"><input aria-label="Kunci '+ 'ABCD'[j]+'" type="radio" name="key'+i+'" value="'+j+'" '+(j===r.key?'checked':'')+'>'+ 'ABCD'[j]+'<input type="text" required maxlength="54" placeholder="Pilihan '+ 'ABCD'[j]+'" value="'+esc(o)+'"></label>').join('')+'</div><small>Tandai lingkaran di samping jawaban yang benar.</small></div>').join('')
}
function imageEditor(r,i){
 const kind=r.kind||'text',img=r.image||'';
 return '<div class="image-edit stack"><label>Tipe soal<select data-kind="'+i+'"><option value="text" '+(kind==='text'?'selected':'')+'>Teks</option><option value="mixed" '+(kind==='mixed'?'selected':'')+'>Teks + gambar</option><option value="image" '+(kind==='image'?'selected':'')+'>Gambar utama</option></select></label>'+
 (kind!=='text'?'<div class="image-preview">'+(img?'<img alt="Pratinjau gambar" src="/gambar/'+esc(img)+'">':'<b class="red">Gambar belum tersedia</b>')+(r.filename?'<small>File: '+esc(r.filename)+'</small>':'')+'<input aria-label="Unggah gambar soal '+(i+1)+'" type="file" data-image="'+i+'" accept="image/jpeg,image/png,image/webp">'+(img?btn('removeimg'+i,'Hapus gambar','close','small'):'')+'<small>JPG, PNG, WebP · maks. 5 MB. Gambar dapat menyusul.</small></div>':'')+'</div>'
}
document.addEventListener('change',async e=>{
 const el=e.target;if(!editing||busy)return;
 if(el.dataset.kind!==undefined){
   let i=+el.dataset.kind,old=quiz.rows[i].image,oldKind=quiz.rows[i].kind||'mixed';collect();
   if(el.value==='text'&&old){if(!confirm('Ubah ke soal teks dan lepas gambar?')){quiz.rows[i].kind=oldKind;drawRows();return}quiz.rows[i].image='';quiz.rows[i].filename=''}
   if(el.value==='text')quiz.rows[i].filename='';drawRows();return
 }
 if(el.dataset.image!==undefined&&el.files[0]){
   const i=+el.dataset.image,file=el.files[0];if(file.size>5*1024*1024){toast('Ukuran gambar maksimal 5 MB.');el.value='';return}
   collect();busy=true;el.disabled=true;
   try{const x=await api('image',file);collect();quiz.rows[i].image=x.image;quiz.rows[i].filename=file.name.slice(0,120);drawRows();toast('Gambar siap. Simpan kuis untuk menyimpan perubahan.')}
   catch(err){toast(err.message);el.disabled=false;el.value=''}finally{busy=false}
 }
});
function collect(){
 let f=new FormData($('#builder'));quiz={winners:Number(f.get('winners')),sponsor:f.get('sponsor').trim(),title:f.get('title'),event:f.get('event'),reveal:f.has('reveal'),mode:f.get('mode'),rows:Array.from(document.querySelectorAll('.question'),(el,i)=>({kind:el.querySelector('[data-kind]').value,image:quiz.rows[i]?.image||'',filename:quiz.rows[i]?.filename||'',text:el.querySelector('[name=text]').value,sec:+el.querySelector('[type=number]').value,key:+f.get('key'+i),opts:[...el.querySelectorAll('[type=text]')].map(n=>n.value)}))}
}
function controller(){
 if(editing)return;
 head('Pemandu',v.sponsor);let p=v.phase,final=p==='final',lobby=p==='lobby';
 let next=v.i+1===v.n?'Umumkan pemenang':'Soal berikutnya';
 show('<section class="controller stack"><div class="spread"><div><h2>'+esc(v.title)+'</h2><small>'+esc(v.event)+'</small></div><a class="btn small" target="_blank" rel="noopener" href="/layar?pin='+pin+'">'+icon('screen')+'Buka layar utama</a></div><div class="box stack"><div class="spread"><div><div class="status">'+(final?'Sesi selesai':lobby?'PIN kuis':'Soal '+(v.i+1)+' dari '+v.n)+'</div><div class="controlstat red">'+(lobby?pinText(pin):p==='open'?'<span id="sec"></span>':final?'Hasil akhir':p==='rank'?'Peringkat':'Waktu habis')+'</div></div><div class="center"><div class="status">Peserta</div><div class="controlstat total">'+v.total+'</div></div></div>'+
 (lobby?'<p>Bagikan layar utama lewat proyektor. Setelah kuis dimulai, peserta baru tidak bisa masuk.</p><p>Jumlah pemenang: <b>'+fmt(v.winners??3)+'</b></p><p>Alamat peserta <b>'+esc(v.base)+'</b></p>':p==='open'||p==='result'?'<h2>'+esc(v.text)+'</h2>'+(v.image?'<img class="host-question-image" alt="Gambar soal" src="'+esc(v.image)+'"><small class="red"><b class="imageFailures">'+fmt(v.imageFailures||0)+'</b> peserta melaporkan gambar gagal dimuat.</small>':'')+'<p><b class="answered">'+v.answered+'</b> dari '+v.total+' peserta sudah menjawab.</p>'+(p==='result'?'<b>Kunci '+ 'ABCD'[v.key]+' · '+esc(v.opts[v.key])+'</b>':''):'')+
 (p==='rank'||final?v.board.map(x=>'<div class="rankrow">'+x.rank+'. '+esc(x.name)+'<strong>'+fmt(x.score)+'</strong></div>').join(''):'')+
 (final?'<div class="pair"><a class="btn primary" href="/api/pdf">'+icon('download')+'Unduh PDF</a><a class="btn pine" href="/api/xlsx">'+icon('download')+'Unduh Excel</a></div>'+btn('edit','Siapkan kuis lagi','plus',''):lobby?btn('next','Mulai kuis','play'):p==='open'?btn('close','Tutup jawaban','lock','pine'):(p==='result'&&v.mode!=='end'?btn('rank','Tampilkan peringkat','rank','pine'):'')+(p==='result'&&v.mode==='each'?'':btn('next',next)))+'</div>'+(!final?btn('stop',lobby?'Batalkan sesi':'Akhiri lebih awal','close','ghost red'):'')+'</section>');counts();tick()
}
let busy=false;
async function action(cmd){
 if(busy)return;
 try{
 if(demo)return previewAction(cmd);
 if(cmd==='audio'){ac=ac||new AudioContext();await ac.resume();sound=!sound;stageTools();audioUpdate();if(sound)fx(530);return}
 if(cmd==='full'){if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();return}
 if(cmd==='edit'){editor();return}
 if(cmd==='back'){editing=false;controller();return}
 if(cmd==='import'){$('#file').click();return}
 if(editing){
 collect();
 if(cmd.startsWith('removeimg')){let i=+cmd.slice(9);quiz.rows[i].image='';quiz.rows[i].filename='';drawRows();return}
 if(cmd==='add'||cmd.startsWith('del')){
 if(cmd==='add'){if(quiz.rows.length>=60)return toast('Maksimal 60 soal.');quiz.rows.push({text:'',opts:['','','',''],sec:20,key:0})}
 else quiz.rows.splice(+cmd.slice(3),1);
 drawRows();if(cmd==='add')$('#rows').lastElementChild.querySelector('[name=text]').focus();return}
 if(!$('#builder').reportValidity())return;
 if(cmd==='new'){const missing=quiz.rows.flatMap((r,i)=>r.kind!=='text'&&!r.image?[i+1]:[]);if(missing.length)return toast('Gambar belum tersedia pada soal '+missing.join(', ')+'. Simpan draf terlebih dahulu.')}
 if(cmd==='new'&&v.phase==='final'&&!confirm('Hasil sesi terakhir akan diganti. Sudah unduh laporannya?'))return;
 }
 if(cmd==='stop'&&!confirm('Akhiri sesi sekarang?'))return;
 if(cmd==='close'&&!confirm('Tutup waktu menjawab sekarang?'))return;
 busy=true;
 let x=await api('command',{op:cmd,pin,rev:v.rev,quiz:editing?quiz:undefined});
 if(cmd==='save')toast('Kuis tersimpan.');
 if(cmd==='new'){pin=x.pin;editing=false;v={};connect();window.scrollTo(0,0)}
 }catch(e){toast(e.message)}finally{busy=false}
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b||b.disabled)return;
 if(b.dataset.do)return action(b.dataset.do);
 if(b.dataset.a!=null&&!waiting&&v.choice==null){
 if(demo)return previewAnswer(+b.dataset.a);
 if(socket?.readyState!==1)return toast('Tunggu koneksi tersambung.');
 waiting=true;socket.send(JSON.stringify({pin,i:v.i,a:+b.dataset.a}));play()
 }
});
if(!demo){
 if(role==='owner'){}
 else if(role==='host')hostHome();
 else if(role==='stage'||(params.has('main')&&pin))connect();
 else entry()
}

