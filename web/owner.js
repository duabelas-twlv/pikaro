'use strict';
if(role==='owner'){
let report=null,tab='ringkas',filters={};
const kindLabels={'akses':'Akses halaman','gabung':'Bergabung baru','login berhasil':'Login berhasil','login gagal':'Login gagal','login dibatasi':'Login dibatasi','reconnect':'Sambung ulang','gambar gagal':'Gambar gagal'};
const dims={device:'Perangkat',os:'Sistem operasi',browser:'Browser',country:'Negara',region:'Provinsi',city:'Kota',source:'Sumber kunjungan'};
const table=(headers,rows,style='')=>'<div class="analytics-scroll '+style+'" tabindex="0" role="region" aria-label="Tabel, geser horizontal bila perlu"><table><thead><tr>'+headers.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x??'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table>'+(!rows.length?'<p class="muted">Belum ada data pada filter ini.</p>':'')+'</div>';
const summary=(label,n,detail)=>'<div class="box metric"><small>'+esc(label)+'</small><h2>'+fmt(n)+'</h2><small>'+esc(detail)+'</small></div>';
function loginOwner(){
 head('Pemilik');show('<form id="owner-entry" class="entry">'+mascot+'<h1>Analytics</h1><p>Masuk dengan kata sandi pemilik.</p><input name="key" type="password" autocomplete="current-password" required placeholder="Kata sandi pemilik" aria-label="Kata sandi pemilik"><button class="primary">Masuk '+icon('arrow')+'</button></form>');
 $('#owner-entry').onsubmit=async e=>{e.preventDefault();const b=e.currentTarget.querySelector('button');b.disabled=true;try{await api('owner-login',Object.fromEntries(new FormData(e.currentTarget)));await fetchReport()}catch(err){toast(err.message);b.disabled=false}}
}
const qs=()=>new URLSearchParams(filters).toString();
async function fetchReport(){
 const r=await fetch('/api/owner-report?'+qs());
 if(r.status===403){loginOwner();return}
 const x=await r.json();if(!r.ok)throw Error(x.error||'Laporan gagal dimuat.');
 report=x;filters={...filters,from:x.from_date,to:x.to_date};dashboard();
}
function dashboard(){
 const r=report;
 head('Analytics pemilik');
 const eventOpts=[...new Set(r.options.map(x=>x[0]).filter(Boolean))];
 const titleOpts=[...new Set(r.options.filter(x=>!filters.event||x[0]===filters.event).map(x=>x[1]).filter(Boolean))];
 const opts=(values,selected,label)=>'<option value="">'+label+'</option>'+values.map(x=>'<option '+(selected===x?'selected':'')+' value="'+esc(x)+'">'+esc(x)+'</option>').join('');
 const tabs={ringkas:'Ringkasan',acara:'Acara & kuis',akses:'Akses',device:'Perangkat & lokasi',soal:'Engagement',log:'Log akses'};
 show('<section class="analytics stack"><div class="spread"><div><h1>Analytics<span class="red">.</span></h1><p>Pantau aktivitas Pikaro!</p></div><button type="button" id="logout" class="small">Keluar</button></div><form class="box filter-grid" id="filters"><label>Dari<input type="date" name="from" value="'+esc(filters.from)+'" required></label><label>Sampai<input type="date" name="to" value="'+esc(filters.to)+'" required></label><label>Nama acara<select name="event">'+opts(eventOpts,filters.event,'Semua acara')+'</select></label><label>Nama kuis<select name="title">'+opts(titleOpts,filters.title,'Semua kuis')+'</select></label><button class="primary">Terapkan</button></form><div class="spread analytics-links"><small>WIB · data akses mentah 30 hari · sesi 365 hari</small><div class="tools"><a class="btn small" href="/api/owner-pdf?'+esc(qs())+'">Unduh PDF ringkasan</a><a class="btn small" href="/api/owner-xlsx?'+esc(qs())+'">Unduh Excel</a></div></div><nav class="analytics-tabs">'+Object.entries(tabs).map(([k,v])=>'<button class="'+(tab===k?'pine':'small')+'" type="button" data-tab="'+k+'">'+v+'</button>').join('')+'</nav><div id="analytics-content" class="stack"></div></section>');
 $('#filters').onsubmit=async e=>{e.preventDefault();filters=Object.fromEntries(new FormData(e.currentTarget));try{await fetchReport()}catch(err){toast(err.message)}};
 $('[name=event]').onchange=e=>{$('[name=title]').innerHTML=opts([...new Set(r.options.filter(x=>!e.target.value||x[0]===e.target.value).map(x=>x[1]))],'','Semua kuis')};
 $('#logout').onclick=async()=>{await api('owner-logout',{});report=null;loginOwner()};
 document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{tab=b.dataset.tab;dashboard()});content();
}
function content(){
 const r=report,el=$('#analytics-content'),sum=(i)=>r.sessions.reduce((n,x)=>n+x[i],0),g=(role,kind)=>r.groups.find(x=>x[0]===role&&x[1]===kind)||[null,null,0,0];
 if(tab==='ringkas')el.innerHTML='<div class="analytics-metrics">'+summary('Akses pemandu',g('Pemandu','akses')[2],g('Pemandu','akses')[3]+' browser unik')+summary('Akses peserta',g('Peserta','akses')[2],g('Peserta','akses')[3]+' browser unik')+summary('Sesi kuis',r.sessions.length,'Sesi dibuat pada periode')+summary('Peserta bergabung',sum(5),'Total partisipasi antar sesi')+'</div><div class="box stack"><h3>Partisipasi</h3>'+[['Bergabung',sum(5)],['Menjawab soal pertama',sum(6)],['Menjawab soal terakhir',sum(7)],['Menjawab semua soal',sum(8)]].map(([label,n])=>'<div><div class="spread"><b>'+label+'</b><b>'+fmt(n)+'</b></div><div class="analytics-bar"><i style="width:'+Math.min(100,100*n/Math.max(1,sum(5)))+'%"></i></div></div>').join('')+'<small>Partisipasi dihitung per sesi, bukan orang unik. Kunjungan tanpa PIN tidak dikaitkan ke acara tertentu.</small></div>';
 else if(tab==='acara')el.innerHTML='<div class="box stack"><h3>Riwayat acara & kuis</h3>'+table(['ID sesi','Waktu','Acara','Kuis','Status','Gabung','Semua soal','Jawaban'],r.sessions.map(x=>[...x.slice(0,6),x[8],x[9]]))+'</div>';
 else if(tab==='akses')el.innerHTML=['Pemandu','Peserta','Pemilik'].map(role=>'<div class="box stack"><h3>'+role+'</h3>'+table(['Aktivitas','Jumlah','Browser unik'],r.groups.filter(x=>x[0]===role).map(x=>[kindLabels[x[1]]||x[1],x[2],x[3]]))+'</div>').join('')+'<div class="box stack"><h3>Tren harian (WIB)</h3>'+table(['Tanggal','Peran','Aktivitas','Jumlah','Browser unik'],r.daily)+'</div>';
 else if(tab==='device')el.innerHTML=Object.entries(dims).map(([key,label])=>'<div class="box stack"><h3>'+label+'</h3>'+table(['Peran','Kategori','Akses','Browser unik'],r.dims[key])+(key==='city'?'<small>Perkiraan lokasi dari jaringan/IP, bukan GPS. Lokasi kosong berarti Cloudflare belum menyediakan data pada saat akses.</small>':'')+'</div>').join('');
 else if(tab==='soal')el.innerHTML='<div class="box stack"><h3>Analisis per soal</h3>'+table(['Acara','Kuis','ID sesi','Soal','Pertanyaan','Peserta','Menjawab','Benar','Rata-rata ms'],r.questions,'engagement-table')+'</div>';
 else el.innerHTML='<div class="box stack"><h3>Log akses</h3><small>'+fmt(r.details.length)+' dari '+fmt(r.detail_count)+' aktivitas terbaru. Excel memuat seluruh log pada filter hingga 10.000 baris; persempit filter jika lebih banyak. IPv4 dan IPv6 ditampilkan utuh. Geser tabel ke samping untuk melihat semua kolom. IP tidak tersedia setelah retensi.</small>'+table(['Waktu','Peran','Aktivitas','Acara','Kuis','IP','Perangkat','OS','Browser','Negara','Provinsi','Kota','Sumber'],r.details,'access-table')+'</div>';
 if(r.snapshot_errors)el.insertAdjacentHTML('afterbegin','<p class="red">Peringatan: '+fmt(r.snapshot_errors)+' snapshot sesi gagal disimpan selama proses ini.</p>');
 if(r.dropped)el.insertAdjacentHTML('afterbegin','<p class="red">Peringatan: '+fmt(r.dropped)+' log tidak tercatat karena antrean penuh selama proses ini.</p>');
}
fetchReport().catch(e=>{toast(e.message);loginOwner()});
}
