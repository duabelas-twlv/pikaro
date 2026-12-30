# ⚡ Pikaro! — v1.0.0

Platform kuis interaktif berbasis web yang dapat di-host sendiri. Pemandu mengatur kuis, peserta bergabung memakai PIN atau QR code, dan layar utama menampilkan soal, peringkat, serta podium. Hasil dapat diunduh sebagai PDF dan Excel.

## Fitur

- Satu kata sandi pemandu, tanpa akun peserta.
- Kuis berbatas waktu, skor ketepatan dan kecepatan, serta peringkat yang dapat diatur.
- 1, 3, 5, atau 10 pemenang; podium dan ekspor PDF/XLSX.
- Impor soal Excel, dukungan koneksi ulang, musik dan animasi.
- Python, SQLite, WebSocket, dan antarmuka web tanpa layanan cloud wajib.

## Uji bersama di Linux Mint

Gunakan laptop dan HP di jaringan Wi-Fi privat yang sama. Buka terminal dari folder yang memuat mulai.sh.

```bash
bash mulai.sh wifi
```

Pertama kali, laptop perlu internet, Python 3.10+ (diuji dengan 3.12) dan python3-venv. Jika belum ada, jalankan `sudo apt install python3-venv`. Pemasangan paket Python hanya di folder .venv. Bila ada VPN atau banyak kartu jaringan, berikan IP Wi-Fi laptop setelah kata wifi. Untuk mencoba sendiri di satu laptop, jalankan `bash mulai.sh` tanpa wifi.

1. Buka alamat **/pemandu** yang dicetak di terminal. Untuk pengujian lokal, masukkan kata sandi sementara yang dicetak saat server mulai. Pada production gunakan kata sandi tetap yang dikonfigurasi pengelola. Jangan proyeksikan terminal atau halaman ini. Kata sandi pemandu berbeda dari PIN peserta.
2. Edit tiga soal bawaan atau pilih **Contoh Excel**. Pertahankan baris judul di lembar pertama. Isi empat pilihan berbeda, satu kunci A–D dan 5–120 detik. Gunakan nilai langsung tanpa rumus. Pilih **Impor Excel**. Maksimal 60 soal, 150 karakter per soal, 54 per opsi. Gunakan huruf Latin tanpa emoji.
3. Isi kolom Powered by bila diperlukan, misalnya Tim Acara. Pilih 1, 3, 5 atau 10 pemenang. Tiga teratas tampil di podium, pemenang lainnya dalam daftar. Hanya peserta dengan poin positif masuk daftar pemenang; laporan Excel mencakup seluruh peserta. Pilih waktu menampilkan peringkat. Mode setiap soal memberi jeda untuk pembahasan, lalu pemandu menekan **Tampilkan peringkat** sebelum lanjut. Mode manual boleh melewatkannya. Mode akhir langsung menuju podium setelah pembahasan terakhir. Jika pembahasan dimatikan, layar hanya mengumumkan waktu habis.
4. Klik **Buka ruang tunggu**, lalu **Buka layar utama**. Pindahkan tab kedua ke proyektor. Aktifkan suara dan layar penuh di sana. Musik hanya dimainkan di ruang tunggu dan podium. Gerakan mengikuti pengaturan kurangi animasi di perangkat.
5. Peserta pindai QR atau buka alamat yang tampil dan ketik PIN, lalu isi nama panggilan unik. Pastikan jumlah peserta sudah sesuai sebelum mulai. Jaringan tamu yang mengisolasi perangkat bisa membuat HP gagal tersambung.
6. Mulai kuis. Peserta baru tidak bisa masuk setelah mulai. Bila terputus, buka lagi dengan peramban dan perangkat yang sama tanpa menghapus cookie. Tombol tutup jawaban mengakhiri waktu lebih awal. Pemandu bisa membuka lagi /pemandu jika perlu.
7. **Unduh PDF dan Excel sebelum membuka sesi berikutnya.** Aplikasi ini menyimpan satu draf dan satu sesi terakhir di data/pikaro.db. Sesi baru mengganti data sesi sebelumnya. Lindungi folder data dan berkas laporan. Matikan server dengan Ctrl+C setelah selesai.

## Cara menghitung poin

Server menerima satu jawaban pertama tiap peserta per soal. Jawaban salah, terlambat, atau kosong mendapat 0. Jawaban benar mendapat 1.000 dikurangi pembulatan 500 kali proporsi waktu yang sudah terpakai. Waktu dihitung saat jawaban sampai ke server. Urutan seri ditentukan dari jumlah benar, lalu total waktu jawaban benar yang lebih singkat, lalu urutan bergabung. Hanya peserta yang mendapat poin masuk podium. Nama panggilan tidak memverifikasi identitas. Satu orang masih bisa memakai beberapa perangkat.

## Sebelum acara besar

Mode Wi-Fi memakai HTTP hanya untuk uji di jaringan privat. Untuk akses internet, gunakan HTTPS melalui reverse proxy terpercaya. Jalankan satu proses dan satu replika, dengan volume persisten yang dapat ditulis UID 10001 di `/data`. Atur `PUBLIC_URL` ke URL HTTPS penuh tanpa path, `PIKARO_KEY` ke kata sandi unik minimal 12 karakter (lebih panjang disarankan), dan `PIKARO_PRODUCTION=1` agar kata sandi tidak dicetak pada startup. Jangan menyimpan kata sandi di Git. Teruskan Host asli dan WebSocket `/ws` ke port aplikasi. Proxy harus membersihkan header alamat IP yang tidak terpercaya; hanya proxy terpercaya boleh mengakses origin. Login membatasi lima percobaan per menit per alamat IP, namun bukan pengganti perlindungan proxy terhadap trafik berbahaya. Jangan membatasi seluruh peserta berdasarkan satu IP Wi-Fi venue.

Contoh build image:

```bash
docker build -t pikaro:1.0.0 .
```

Konfigurasi HTTPS, penyimpanan, dan backup disesuaikan oleh pengelola infrastruktur. Jangan menerbitkan origin HTTP secara langsung ke internet.

### Pengujian

`python uji.py 12` menjalankan uji lokal dengan data sintetis terisolasi setelah dependensi terpasang. Untuk load test yang diizinkan pengelola, sesuaikan jumlah peserta dan batas file terbuka (minimal 4096 untuk 1000 klien). Hasil tidak menjamin kapasitas semua jaringan. Peserta dalam jumlah besar, jaringan venue, dan pola menjawab serempak harus diuji secara terpisah.

Sebelum dipakai, cek QR dari belakang ruangan, jawaban lewat HP, teks terpanjang pada LED, audio, koneksi ulang, mode peringkat dan laporan. Ulangi uji beban pada infrastruktur acara dengan izin pengelola. Jangan menganggap hasil lokal sebagai jaminan kapasitas acara.

Pikaro! — Kepencet Studio, by Dua Belas (TWLV) • © 2026 Dua Belas (TWLV) • TWLV-PIKARO • https://lynk.id/duabelas-twlv
DM Sans disertakan dengan lisensi di web/OFL.txt. Musik instrumental dibuat dengan Sound untuk Pikaro!.

## Hak penggunaan

Source dipublikasikan untuk transparansi. Belum ada lisensi open-source yang diberikan untuk kode dan aset milik Dua Belas (TWLV); hak cipta tetap pada pemiliknya. Font DM Sans mengikuti SIL Open Font License yang disertakan. Musik instrumental orisinal dibuat untuk aplikasi melalui Sound.
