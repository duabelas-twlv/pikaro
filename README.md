# ⚡ Pikaro! — v1.1.0

Platform kuis interaktif yang dapat di-host sendiri. Pemandu menyiapkan kuis, peserta bergabung dengan PIN atau QR, dan layar utama menampilkan soal, peringkat, serta podium.

## Apa yang baru

- Kuis teks, teks + gambar, atau gambar. Gambar dapat diunggah setelah impor Excel; kuis tidak dapat dimulai sebelum semua gambar yang wajib tersedia.
- Template Excel dengan pilihan tipe soal dan kunci jawaban.
- Analytics pemilik dengan kata sandi terpisah, filter acara/kuis/tanggal, dan ekspor PDF/XLSX.
- Statistik akses menurut peran, perangkat, sistem operasi, browser, perkiraan lokasi jaringan, sumber kunjungan dan partisipasi.
- Gambar peserta dikompresi hingga 100 KB, gambar layar utama hingga 300 KB. Waktu persiapan gambar menyesuaikan jumlah peserta sebelum timer jawaban dimulai.

## Mulai mencoba

Butuh Python 3.12 dan dependensi pada requirements.txt. Untuk Linux Mint:

```bash
bash mulai.sh
```

Gunakan `bash mulai.sh wifi` untuk pengujian di jaringan privat yang sama. Skrip membuat virtual environment, memasang dependensi, dan mencetak kata sandi sementara lokal bila belum dikonfigurasi. Jangan proyeksikan terminal. HTTP hanya untuk pengujian jaringan privat.

- **/**: peserta, bergabung menggunakan PIN atau QR.
- **/pemandu**: pemandu, membuat dan menjalankan kuis.
- **/analitik**: pemilik, melihat analytics dan laporan.
- **/layar?pin=...**: layar utama, dibuka dari halaman pemandu.

Siapkan maksimal 60 soal, empat pilihan berbeda, kunci A–D dan 5–120 detik per soal. Gunakan pilihan tipe pada template Excel. Untuk soal bergambar pilih JPG, PNG atau WebP maksimal 5 MB; unggah gambar dari editor jika belum tersedia. Nama file dalam Excel adalah referensi, bukan gambar yang otomatis terunggah. Periksa jumlah peserta sebelum mulai.

Poin jawaban benar berkisar 500–1000 menurut waktu jawaban diterima server; salah atau terlambat mendapat nol. Unduh hasil PDF/XLSX sebelum membuka sesi berikutnya. Aplikasi menyimpan satu draf dan satu sesi terakhir; analytics menyimpan ringkasan lintas sesi.

## Self-hosting

```bash
docker build -t pikaro:1.1.0 .
```

Jalankan satu proses dan satu replika, gunakan volume persisten di `/data` yang dapat ditulis UID 10001, dan HTTPS melalui reverse proxy terpercaya. Atur `PUBLIC_URL` ke alamat HTTPS penuh tanpa path serta `PIKARO_KEY` dan `PIKARO_OWNER` ke kata sandi unik dan berbeda, minimal 12 karakter. Simpan rahasia di konfigurasi privat yang tidak masuk Git; jangan memasukkannya dalam perintah yang menyimpan history. Login pemilik tidak memerlukan username atau OTP.

`PIKARO_PRODUCTION=1` hanya boleh digunakan bila origin tidak dapat diakses langsung oleh klien dan proxy terpercaya menghapus atau menimpa header alamat IP dan lokasi yang berasal dari klien. Bila memakai header geolokasi khusus, atur `PIKARO_SCOPED_GEO=1` hanya setelah konfigurasi proxy yang sesuai dan terverifikasi. Tanpa data lokasi jaringan yang terpercaya, lokasi dapat tampil sebagai tidak diketahui. Proxy harus meneruskan Host asli dan koneksi WebSocket; jangan cache API, halaman autentikasi, atau gambar draf. Gambar pertanyaan yang sedang tampil menggunakan URL temporer dan cache publik berumur pendek.

## Privasi dan keterbatasan

Analytics hanya untuk pemilik. Data kunjungan mencakup IP, kategori perangkat/OS/browser, perkiraan lokasi jaringan dan ID browser pseudonim; bukan GPS atau identitas asli pemilik perangkat. Lokasi IP dapat keliru, terutama melalui VPN atau jaringan seluler. Browser unik tidak identik dengan orang unik. Data akses mentah memiliki retensi 30 hari, ringkasan sesi dan soal 365 hari. Pengelola perlu memberi pemberitahuan data yang sesuai, membatasi akses laporan, serta mengamankan backup dan ekspor. Jangan menyimpan data asli dalam repository.

## Pengujian dan kapasitas

```bash
python uji.py 12
python uji_visual.py 3
```

Kedua pengujian memakai database sementara dan server loopback terisolasi dengan data sintetis. Jalankan setelah memasang dependensi. Hasil UAT deployment tertentu menunjukkan 500 peserta dapat menyelesaikan kuis gambar, tetapi latensi bervariasi antarpercobaan; 750 peserta menyelesaikan stress test dengan p95 melewati target 1 detik. Batas ini bukan jaminan kapasitas universal. Uji jaringan venue dan perangkat sebelum acara besar. 1.000 peserta bukan kapasitas tersertifikasi untuk kuis visual v1.1.0.

## Hak penggunaan

Pikaro! — Kepencet Studio, by Dua Belas (TWLV) • © 2026 Dua Belas (TWLV) • TWLV-PIKARO • https://lynk.id/duabelas-twlv

Source dipublikasikan untuk transparansi. Belum ada lisensi open-source yang diberikan untuk kode dan aset milik Dua Belas (TWLV); hak cipta tetap pada pemiliknya. DM Sans mengikuti SIL Open Font License dalam web/OFL.txt. Musik instrumental orisinal dibuat melalui Sound untuk Pikaro!.
