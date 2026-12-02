"""Fitur AI PASARDA (berjalan lokal, tanpa API key). Data berupa harga MINGGUAN.
1. Prediksi harga 4 minggu ke depan -> regresi linear (scikit-learn) + interval kepercayaan 95%.
2. Deteksi anomali harga            -> harga dibandingkan dengan perkiraan model dari riwayat
                                      sebelumnya; selisih yang jauh di luar kewajaran ditandai.

Sumbu waktu model = nomor urut minggu (utils.ke_indeks), jadi minggu yang kosong
(tidak ada data) tetap dihitung sebagai jarak waktu yang benar.
"""
import numpy as np
from sklearn.linear_model import LinearRegression

from db import query
from utils import dari_indeks, ke_indeks, kunci, periode_sekarang

WINDOW = 12        # jumlah titik riwayat (minggu) terakhir yang dipakai melatih model
MIN_N = 5          # minimal titik data agar model dipercaya
HORIZON = 4        # minggu prediksi ke depan
Z_LIMIT = 3.5      # batas skor deviasi robust
REL_MIN = 0.12     # selisih minimal 12% dari perkiraan baru dianggap anomali


# ---------- Ambil data ----------
def ambil_seri(commodity_id, market_id=None, sebelum=None, limit=WINDOW):
    """Deret harga mingguan [(indeks_minggu, harga)] urut lama->baru.
    Tanpa market_id = rata-rata semua pasar. 'sebelum' = (tahun, bulan, minggu): hanya data sebelum periode itu."""
    sql = "SELECT tahun, bulan, minggu, AVG(harga) AS harga FROM price_data WHERE commodity_id=%s"
    args = [commodity_id]
    if market_id:
        sql += " AND market_id=%s"
        args.append(market_id)
    if sebelum:
        sql += " AND (tahun*1000 + bulan*10 + minggu) < %s"
        args.append(kunci(*sebelum))
    sql += " GROUP BY tahun, bulan, minggu ORDER BY tahun DESC, bulan DESC, minggu DESC LIMIT %s"
    args.append(limit)
    return [(ke_indeks(r["tahun"], r["bulan"], r["minggu"]), float(r["harga"]))
            for r in reversed(query(sql, args))]


def _fit(points):
    t0 = points[0][0]
    x = np.array([i - t0 for i, _ in points], dtype=float).reshape(-1, 1)
    y = np.array([h for _, h in points], dtype=float)
    return t0, x, y, LinearRegression().fit(x, y)


# ---------- 1. Prediksi ----------
def prediksi(points, horizon=HORIZON):
    if len(points) < MIN_N:
        return None
    t0, x, y, model = _fit(points)
    n, xs = len(y), x.ravel()
    xbar = xs.mean()
    sxx = ((xs - xbar) ** 2).sum()
    if sxx == 0:
        return None
    fitted = model.predict(x)
    s = max(float(np.sqrt(((y - fitted) ** 2).sum() / (n - 2))), 0.005 * float(y.mean()))

    last = points[-1][0]
    idx, harga, bawah, atas = [], [], [], []
    for h in range(1, horizon + 1):
        i = last + h
        x0 = i - t0
        p = float(model.predict([[x0]])[0])
        se = s * float(np.sqrt(1 + 1 / n + (x0 - xbar) ** 2 / sxx))
        idx.append(i)
        harga.append(round(max(p, 0)))
        bawah.append(round(max(p - 1.96 * se, 0)))
        atas.append(round(p + 1.96 * se))

    fitted_last = float(fitted[-1])
    persen = (harga[-1] - fitted_last) / fitted_last * 100 if fitted_last > 0 else 0.0
    tren = "Naik" if persen > 1 else "Turun" if persen < -1 else "Stabil"
    return {
        "hist_idx": [i for i, _ in points], "hist_harga": [round(h) for _, h in points],
        "idx": idx, "harga": harga, "bawah": bawah, "atas": atas,
        "fitted_terakhir": round(fitted_last),
        "ringkasan": {"tren": tren, "persen": round(persen, 1), "terakhir": round(points[-1][1]),
                      "idx_terakhir": last, "prediksi_akhir": harga[-1],
                      "r2": round(float(model.score(x, y)), 2), "n": n},
    }


# ---------- 2. Anomali ----------
def nilai(points, idx, harga):
    """Nilai kewajaran 'harga' pada minggu ke-'idx' berdasarkan riwayat 'points'. None bila data kurang."""
    if len(points) < MIN_N:
        return None
    t0, x, y, model = _fit(points)
    resid = y - model.predict(x)
    mad = float(np.median(np.abs(resid - np.median(resid))))
    pred = max(float(model.predict([[idx - t0]])[0]), 1.0)
    sigma = max(1.4826 * mad, 0.01 * pred)          # sebaran normal harga (min 1% dari harga)
    dev = harga - pred
    batas = max(Z_LIMIT * sigma, REL_MIN * pred)
    return {"anomali": bool(abs(dev) > batas), "prediksi": round(pred),
            "deviasi_persen": round(dev / pred * 100, 1), "skor": round(abs(dev) / sigma, 1),
            "arah": "lebih tinggi" if dev > 0 else "lebih rendah"}


def cek_anomali(market_id, commodity_id, periode, harga):
    """Dipakai saat admin menginput harga. periode = (tahun, bulan, minggu)."""
    seri = ambil_seri(commodity_id, market_id, sebelum=periode)
    return nilai(seri, ke_indeks(*periode), float(harga))


def scan_anomali(minggu=8):
    """Pindai data 'minggu' terakhir (termasuk minggu ini) -> daftar harga yang mencurigakan."""
    batas = ke_indeks(*periode_sekarang()) - minggu + 1       # indeks minggu paling awal yang dipindai
    awal_muat = kunci(*dari_indeks(max(batas - 26, 0)))        # + ~6 bulan riwayat sebagai pembanding
    rows = query("""SELECT p.id, p.tahun, p.bulan, p.minggu, p.harga, p.market_id, p.commodity_id,
                           m.nama AS pasar, c.nama AS komoditas
                    FROM price_data p JOIN markets m ON m.id=p.market_id
                    JOIN commodities c ON c.id=p.commodity_id
                    WHERE (p.tahun*1000 + p.bulan*10 + p.minggu) >= %s
                    ORDER BY p.market_id, p.commodity_id, p.tahun, p.bulan, p.minggu""",
                 (awal_muat,))
    grup = {}
    for r in rows:
        r["idx"] = ke_indeks(r["tahun"], r["bulan"], r["minggu"])
        grup.setdefault((r["market_id"], r["commodity_id"]), []).append(r)
    hasil = []
    for seri in grup.values():
        for i, r in enumerate(seri):
            if r["idx"] < batas:
                continue
            window = [(x["idx"], float(x["harga"])) for x in seri[max(0, i - WINDOW):i]]
            j = nilai(window, r["idx"], float(r["harga"]))
            if j and j["anomali"]:
                hasil.append({**r, **j})
    return sorted(hasil, key=lambda h: h["skor"], reverse=True)
