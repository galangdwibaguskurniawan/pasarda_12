"""Jalankan sekali setelah import schema.sql:  python seed.py
Membuat akun admin (admin / admin123) dan data harga contoh MINGGUAN (12 minggu terakhir)."""
import random

from werkzeug.security import generate_password_hash

import models as m
from app import app
from db import execute, query
from utils import dari_indeks, ke_indeks, periode_sekarang

BASE = {"Beras Medium": 12500, "Beras Premium": 14800, "Gula Pasir": 17500, "Minyak Goreng Curah": 16000,
        "Daging Ayam Ras": 36000, "Telur Ayam Ras": 28500, "Cabai Merah Besar": 45000,
        "Cabai Rawit Merah": 55000, "Bawang Merah": 38000, "Bawang Putih": 34000}

JUMLAH_MINGGU = 12

with app.app_context():
    if not query("SELECT id FROM users WHERE username='admin'", one=True):
        execute("INSERT INTO users (username, password_hash, nama) VALUES (%s,%s,%s)",
                ("admin", generate_password_hash("admin123"), "Administrator"))
        print("Admin dibuat: admin / admin123 (segera ganti password!)")

    random.seed(7)
    markets, comms = m.all_markets(), m.all_commodities()
    sekarang = ke_indeks(*periode_sekarang())
    n = 0
    for mk in markets:
        for c in comms:
            harga = BASE.get(c["nama"], 20000) * random.uniform(0.96, 1.04)
            for i in range(JUMLAH_MINGGU - 1, -1, -1):          # dari minggu terlama sampai minggu ini
                harga *= random.choice([1, 1, 1.01, 0.99, 1.02, 0.98])
                tahun, bulan, minggu = dari_indeks(sekarang - i)
                try:
                    execute("""INSERT INTO price_data (market_id, commodity_id, tahun, bulan, minggu, harga, status)
                               VALUES (%s,%s,%s,%s,%s,%s,'Stabil')""",
                            (mk["id"], c["id"], tahun, bulan, minggu, round(harga / 100) * 100))
                    n += 1
                except Exception:
                    pass  # sudah ada (UNIQUE KEY)
            m.recompute_status(mk["id"], c["id"])
    m.log_sync("seed", "sukses", "Data contoh mingguan dibuat", n)
    print(f"{n} data harga contoh ditambahkan ({JUMLAH_MINGGU} minggu terakhir).")
