"""Script untuk melanjutkan pengisian data harga komoditas otomatis.
Melanjutkan dari data terakhir yang sudah diinput (misal: Agustus Minggu 2)
sampai ke target (Oktober Minggu 4).
Harga akan melanjutkan dari harga terakhir yang sudah Anda input, sehingga
fluktuasinya mulus, beda-beda tiap pasar/komoditas, dan status Naik/Turun/Stabil
terkalkulasi otomatis.
"""
import random
from app import app
from db import execute, query
import models as m
from utils import ke_indeks, dari_indeks

TARGET_BULAN = 11
TARGET_MINGGU = 1

with app.app_context():
    markets = m.all_markets()
    comms = m.all_commodities()

    if not markets or not comms:
        print("[!] Data pasar atau komoditas belum ada di database.")
        exit(1)

    # Deteksi tahun dari data yang ada di database
    row_tahun = query("SELECT MAX(tahun) AS tahun FROM price_data", one=True)
    tahun_target = row_target = (row_tahun["tahun"] if row_tahun and row_tahun["tahun"] else 2026)

    target_idx = ke_indeks(tahun_target, TARGET_BULAN, TARGET_MINGGU)

    total_ditambahkan = 0
    print(f"[*] Memproses {len(markets)} pasar dan {len(comms)} komoditas...")
    print(f"[*] Target pengisian: s.d. Bulan {TARGET_BULAN} Minggu {TARGET_MINGGU} Tahun {tahun_target}")

    for mk in markets:
        for c in comms:
            # Cari data harga terakhir yang sudah diinput untuk pasar & komoditas ini
            terakhir = query("""
                SELECT tahun, bulan, minggu, harga 
                FROM price_data 
                WHERE market_id = %s AND commodity_id = %s 
                ORDER BY tahun DESC, bulan DESC, minggu DESC 
                LIMIT 1
            """, (mk["id"], c["id"]), one=True)

            if terakhir:
                start_idx = ke_indeks(terakhir["tahun"], terakhir["bulan"], terakhir["minggu"]) + 1
                harga_berjalan = float(terakhir["harga"])
            else:
                # Jika belum ada data sama sekali, mulai dari Juni Minggu 1
                start_idx = ke_indeks(tahun_target, 6, 1)
                harga_berjalan = 25000.0 * random.uniform(0.95, 1.05)

            # Jika start_idx sudah melewati target, lewati
            if start_idx > target_idx:
                continue

            # Generate harga dari periode berikutnya sampai target
            for idx in range(start_idx, target_idx + 1):
                t, b, w = dari_indeks(idx)
                
                # Variasi acak wajar: -2% s/d +2%
                faktor = random.choice([1.0, 1.0, 1.01, 0.99, 1.02, 0.98])
                harga_berjalan = harga_berjalan * faktor
                harga_final = round(harga_berjalan / 100) * 100

                try:
                    execute("""
                        INSERT INTO price_data (market_id, commodity_id, tahun, bulan, minggu, harga, status)
                        VALUES (%s, %s, %s, %s, %s, %s, 'Stabil')
                    """, (mk["id"], c["id"], t, b, w, harga_final))
                    total_ditambahkan += 1
                except Exception:
                    pass  # Abaikan jika sudah ada

            # Hitung ulang status Naik, Turun, Stabil untuk kombinasi ini
            m.recompute_status(mk["id"], c["id"])

    m.log_sync("dummy_lanjutan", "sukses", f"Melanjutkan data harga s.d. Okt M4", total_ditambahkan)
    print(f"[✓] SELESAI! Berhasil menambahkan {total_ditambahkan} data harga baru.")
    print("[✓] Status Naik/Turun/Stabil telah dihitung ulang secara otomatis.")

