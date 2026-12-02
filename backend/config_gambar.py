"""PENGATURAN FOTO / GAMBAR KOMODITAS PASARDA
File ini dibuat agar Anda (dan dosen) bisa mengganti foto komoditas dengan SANGAT MUDAH.

CARA MENGGANTI FOTO:
1. Simpan file foto baru Anda di folder:
   frontend/static/img/komoditas/
   (Contoh: nama filenya 'sayuran_segar.jpg' atau 'bimoli_baru.png')

2. Ubah nama file pada daftar di bawah ini sesuai nama file foto Anda.
   Lalu simpan (Ctrl + S).
   Website akan otomatis menampilkan foto baru tersebut!
"""

# ==============================================================================
# 1. FOTO KARTU UTAMA (Yang tampil di halaman depan dashboard)
# ==============================================================================
FOTO_KARTU_UTAMA = {
    "Bawang": "bawang.jpeg",
    "Beras": "beras.jpg",
    "Cabai": "cabai.jpeg",
    "Daging": "daging.jpeg",
    "Gula": "gula.jpeg",
    "Minyak Goreng": "minyak-goreng.jpeg",
    "Sayuran": "sayuran.jpeg",
    "Tahu & Tempe": "tahu-tempe.jpeg",
    "Telur": "telur.jpeg",
    "Tepung": "tepung.jpeg",
}

# ==============================================================================
# 2. FOTO VARIAN / MEREK DI DALAM KARTU (Yang tampil saat kartu diklik / modal)
# ==============================================================================
FOTO_VARIAN = {
    # --- BERAS ---
    "Beras Medium": "beras-medium.jpg",
    "Beras Premium": "beras-premium.jpg",

    # --- MINYAK GORENG ---
    "Curah / Biasa": "curah.jpeg",
    "Minyak Goreng Curah": "curah.jpeg",
    "Bimoli": "bimoli.jpeg",
    "Minyak Goreng Bimoli": "bimoli.jpeg",
    "Filma": "filma.jpeg",
    "Minyak Goreng Filma": "filma.jpeg",
    "Sania": "sania.jpeg",
    "Minyak Goreng Sania": "sania.jpeg",
    "Minyakita": "minyakita.jpeg",
    "Minyak Goreng Minyakita": "minyakita.jpeg",

    # --- CABAI ---
    "Cabai Merah Besar": "cabai-besar.jpeg",
    "Cabai besar": "cabai-besar.jpeg",
    "Cabai Rawit Merah": "cabai-kecil.jpeg",
    "Cabai rawit": "cabai-kecil.jpeg",
    "Cabai Rawit Hijau": "cabai-rawit-hijau.jpg",

    # --- BAWANG ---
    "Bawang Merah": "bawang-merah.jpeg",
    "Bawang merah": "bawang-merah.jpeg",
    "Bawang Putih": "bawang-putih.jpeg",
    "Bawang putih": "bawang-putih.jpeg",

    # --- DAGING ---
    "Daging Ayam": "daging-ayam.jpg",
    "Daging Sapi": "daging-sapi.jpeg",

    # --- GULA ---
    "Gula Pasir": "gula-pasir.jpeg",
    "Gula pasir": "gula-pasir.jpeg",
    "Gula Kristal Putih": "gula-kristal-putih.jpeg",

    # --- SAYURAN ---
    "Wortel": "wortel.jpeg",
    "Tomat": "tomat.jpeg",

    # --- TAHU & TEMPE ---
    "Tahu": "tahu.jpeg",
    "Tempe": "tempe.jpeg",

    # --- TELUR ---
    "Telur Ayam": "telur-ayam.jpeg",

    # --- TEPUNG ---
    "Tepung Terigu": "tepung-terigu.jpeg",
}
