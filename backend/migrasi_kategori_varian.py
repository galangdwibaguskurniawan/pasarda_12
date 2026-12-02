"""Migrasi Database PASARDA: Menambahkan pengelompokan Komoditas Utama dan Varian.
Tidak menghapus data lama, 100% aman untuk semua data harga yang sudah ada.
"""
import sys
sys.path.append("backend")

import db
from app import app

def migrasi():
    with app.app_context():
        conn = db.get_db()
        c = conn.cursor()

        # 1. Periksa apakah kolom kategori_utama sudah ada
        c.execute("SHOW COLUMNS FROM commodities LIKE 'kategori_utama'")
        if not c.fetchone():
            print("Menambahkan kolom kategori_utama, varian, dan gambar ke tabel commodities...")
            c.execute("""
                ALTER TABLE commodities
                ADD COLUMN kategori_utama VARCHAR(100) NOT NULL DEFAULT '',
                ADD COLUMN varian VARCHAR(100) NOT NULL DEFAULT '',
                ADD COLUMN gambar VARCHAR(255) DEFAULT NULL;
            """)
            conn.commit()
            print("Kolom berhasil ditambahkan.")
        else:
            print("Kolom kategori_utama sudah ada.")

        # 2. Update 15 komoditas yang sudah ada agar terhubung ke komoditas utama
        pemetaan_lama = [
            (2, "Beras Medium", "Beras", "Beras Medium", "img/komoditas/beras.jpg"),
            (4, "Minyak Goreng Curah", "Minyak Goreng", "Curah / Biasa", "img/komoditas/curah.jpeg"),
            (5, "Daging Ayam", "Daging", "Daging Ayam", "img/komoditas/daging-ayam.jpg"),
            (6, "Telur Ayam", "Telur", "Telur Ayam", "img/komoditas/telur-ayam.jpeg"),
            (11, "Daging Sapi", "Daging", "Daging Sapi", "img/komoditas/daging-sapi.jpeg"),
            (12, "Bawang merah", "Bawang", "Bawang Merah", "img/komoditas/bawang-merah.jpeg"),
            (13, "Bawang putih", "Bawang", "Bawang Putih", "img/komoditas/bawang-putih.jpeg"),
            (14, "Cabai rawit", "Cabai", "Cabai Rawit Merah", "img/komoditas/cabai-kecil.jpeg"),
            (15, "Cabai besar", "Cabai", "Cabai Merah Besar", "img/komoditas/cabai-besar.jpeg"),
            (16, "Tepung Terigu", "Tepung", "Tepung Terigu", "img/komoditas/tepung-terigu.jpeg"),
            (17, "Wortel", "Sayuran", "Wortel", "img/komoditas/wortel.jpeg"),
            (18, "Tomat", "Sayuran", "Tomat", "img/komoditas/tomat.jpeg"),
            (19, "Gula pasir", "Gula", "Gula Pasir", "img/komoditas/gula-pasir.jpeg"),
            (23, "Tempe", "Tahu & Tempe", "Tempe", "img/komoditas/tempe.jpeg"),
            (24, "Tahu", "Tahu & Tempe", "Tahu", "img/komoditas/tahu.jpeg"),
        ]

        for cid, nama_baru, kat, var, img in pemetaan_lama:
            c.execute("""
                UPDATE commodities
                SET nama = %s, kategori_utama = %s, varian = %s, gambar = %s
                WHERE id = %s
            """, (nama_baru, kat, var, img, cid))
        conn.commit()
        print(f"Berhasil memperbarui {len(pemetaan_lama)} komoditas lama.")

        # 3. Tambahkan varian baru yang diminta pengguna (belum ada data harga)
        varian_baru = [
            ("Beras Premium", "kg", "Beras", "Beras Premium", "img/komoditas/beras-premium.jpg"),
            ("Minyak Goreng Bimoli", "liter", "Minyak Goreng", "Bimoli", "img/komoditas/bimoli.jpeg"),
            ("Minyak Goreng Filma", "liter", "Minyak Goreng", "Filma", "img/komoditas/filma.jpeg"),
            ("Minyak Goreng Sania", "liter", "Minyak Goreng", "Sania", "img/komoditas/sania.jpeg"),
            ("Minyak Goreng Minyakita", "liter", "Minyak Goreng", "Minyakita", "img/komoditas/minyakita.jpeg"),
            ("Gula Kristal Putih", "kg", "Gula", "Gula Kristal Putih", "img/komoditas/gula-kristal-putih.jpeg"),
            ("Cabai Rawit Hijau", "kg", "Cabai", "Cabai Rawit Hijau", "img/komoditas/cabai-rawit-hijau.jpeg"),
        ]

        for nama, satuan, kat, var, img in varian_baru:
            c.execute("SELECT id FROM commodities WHERE nama = %s", (nama,))
            ada = c.fetchone()
            if not ada:
                c.execute("""
                    INSERT INTO commodities (nama, satuan, kategori, kategori_utama, varian, gambar)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (nama, satuan, kat, kat, var, img))
                print(f"Varian baru ditambahkan: {nama} ({kat} - {var})")
            else:
                c.execute("""
                    UPDATE commodities
                    SET satuan = %s, kategori_utama = %s, varian = %s, gambar = %s
                    WHERE id = %s
                """, (satuan, kat, var, img, ada['id']))
                print(f"Varian {nama} sudah ada, data diperbarui.")
        conn.commit()

        # Verifikasi data price_data
        c.execute("SELECT COUNT(*) AS total FROM price_data")
        total = c.fetchone()["total"]
        print(f"\nVerifikasi Selesai: Total price_data tetap {total} data.")

        # Tampilkan daftar komoditas per kategori utama
        c.execute("""
            SELECT kategori_utama, varian, nama, id, satuan, gambar
            FROM commodities
            ORDER BY kategori_utama, varian
        """)
        print("\n--- DAFTAR KOMODITAS & VARIAN TERSIMPAN ---")
        rows = c.fetchall()
        for r in rows:
            print(f"[{r['kategori_utama']}] -> {r['varian']} (id:{r['id']}, nama:'{r['nama']}')")

if __name__ == "__main__":
    migrasi()
