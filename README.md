# PASARDA — Platform Informasi Harga Pangan Lamongan

Flask + MySQL (Laragon) + Bootstrap 5 + Chart.js

**Pembaruan harga dilakukan 1 minggu sekali, tanpa tanggal.** Setiap harga dicatat per
*Tahun – Bulan – Minggu* (mis. Oktober 2026, Minggu 1). Satu bulan = 4 minggu.

## Cara menjalankan dari awal (Windows + Laragon)

1. **Nyalakan Laragon** → klik **Start All** (pastikan MySQL aktif).
2. **Ekstrak** `pasarda12.zip`, lalu buka terminal di folder `pasarda12`
   (Laragon → *Terminal*, atau CMD: `cd C:\laragon\www\pasarda12`).
3. **Buat lingkungan Python & pasang library:**
   Di CMD:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
   Jika memakai PowerShell, gunakan `.\venv\Scripts\Activate.ps1` untuk mengaktifkan
   lingkungan virtual.
4. **Buat database dari nol** (otomatis membuat `pasarda_db`, semua tabel, data pasar & komoditas):
   ```
   python setup_db.py
   ```
   Ketik `YA` saat diminta. *Perhatian: database `pasarda_db` lama akan dihapus.*
   Alternatif tanpa terminal: buka HeidiSQL/phpMyAdmin → import file `schema_reset.sql`.
5. **Isi akun admin + data contoh 12 minggu:**
   ```
   python seed.py
   ```
6. **Jalankan aplikasi:**
   ```
   python app.py
   ```
7. Buka **http://127.0.0.1:5000**. Login admin di **/login** — `admin` / `admin123` (segera ganti).

Lain kali cukup: nyalakan Laragon → aktifkan lingkungan virtual (`venv\Scripts\activate`
di CMD atau `.\venv\Scripts\Activate.ps1` di PowerShell) → `python app.py`.

Jika MySQL Laragon memakai password atau port lain, sesuaikan variabel `DB_PASSWORD`
dan `DB_PORT` di `config.py` sebelum menjalankan `python setup_db.py`.

## Cara pakai

**Admin (input mingguan)** — menu *Admin → Input harga mingguan*:
pilih **Tahun, Bulan, Minggu** dan **Pasar**, isi harga semua komoditas, **Simpan semua**.
Isian awal otomatis berisi harga minggu sebelumnya, tinggal ubah yang berubah. Kolom
dikosongkan = tidak ada data minggu itu. Pilihan periode sudah terisi "minggu ini"
(dihitung dari kalender: tgl 1–7 = Minggu 1, 8–14 = Minggu 2, 15–21 = Minggu 3, 22–akhir = Minggu 4),
tetapi boleh diganti bebas. Periode di masa depan ditolak.

**Pengguna (melihat harga)** — halaman **Dashboard**: klik **Tahun → Bulan → Minggu**.
- Dibuka pertama kali: langsung menampilkan **periode terbaru** yang ada datanya.
- Klik sebuah bulan (mis. **Okt**): otomatis menampilkan minggu terakhir yang sudah ada datanya,
  lalu pilih **Minggu 1–4** sesuai keinginan.
- Titik kuning = bulan ini; tombol pudar = belum ada data. Tombol **Lihat harga terbaru** kembali ke data terbaru.

Halaman lain (Daftar Harga, Bandingkan, Simulasi Belanja) memakai pilihan Tahun / Bulan / Minggu yang sama;
Grafik Tren memakai rentang "N minggu terakhir".

## Fitur AI (lokal, tanpa API key)
- **Prediksi harga 4 minggu** (`/prediksi`): regresi linear scikit-learn dari 12 minggu terakhir + interval kepercayaan 95%.
- **Deteksi anomali** (`/admin/anomali/`): harga dibandingkan perkiraan model; selisih jauh di luar kewajaran
  (skor > 3.5 dan > 12%) ditandai. Saat admin menginput harga yang janggal, sistem meminta konfirmasi sebelum menyimpan.
- Minimal 5 minggu data per pasar/komoditas. Uji cepat: input harga Beras Medium Rp 150.000 di form admin.

## Pengaturan
- Jumlah minggu per bulan: `MINGGU_MAX` di `utils.py` (default 4; ubah ke 5 bila perlu — database sudah mendukung 1–5).
