"""Query-query inti: harga, status otomatis, log. Semua periode = (tahun, bulan, minggu)."""
from db import query, execute
from utils import kunci

# Ekspresi SQL pengurut periode (identik dengan utils.kunci)
KEY = "(p.tahun*1000 + p.bulan*10 + p.minggu)"


def all_markets():
    return query("SELECT * FROM markets ORDER BY nama")


def all_commodities():
    return query("SELECT * FROM commodities ORDER BY kategori_utama, nama")


def commodities_by_main_category():
    """Mengambil semua komoditas/varian dikelompokkan berdasarkan kategori_utama."""
    rows = query("SELECT * FROM commodities ORDER BY kategori_utama, id")
    res = {}
    for r in rows:
        kat = r.get("kategori_utama") or r["nama"]
        res.setdefault(kat, []).append(r)
    return res


def latest_period():
    """Periode terbaru yang punya data -> {'tahun','bulan','minggu'} atau None."""
    return query("""SELECT tahun, bulan, minggu FROM price_data
                    ORDER BY tahun DESC, bulan DESC, minggu DESC LIMIT 1""", one=True)


def periode_tersedia():
    """Himpunan {(tahun, bulan, minggu)} yang sudah ada datanya."""
    rows = query("SELECT DISTINCT tahun, bulan, minggu FROM price_data")
    return {(r["tahun"], r["bulan"], r["minggu"]) for r in rows}


def _filters(f):
    where, args = [], []
    if f.get("pasar"):
        where.append("p.market_id = %s"); args.append(f["pasar"])
    if f.get("komoditas"):
        where.append("p.commodity_id = %s"); args.append(f["komoditas"])
    if f.get("tahun"):
        where.append("p.tahun = %s"); args.append(f["tahun"])
    if f.get("bulan"):
        where.append("p.bulan = %s"); args.append(f["bulan"])
    if f.get("minggu"):
        where.append("p.minggu = %s"); args.append(f["minggu"])
    if f.get("q"):
        where.append("(c.nama LIKE %s OR m.nama LIKE %s)")
        args += [f"%{f['q']}%"] * 2
    return (" WHERE " + " AND ".join(where)) if where else "", args


_FROM = """
FROM price_data p
JOIN markets m ON m.id = p.market_id
JOIN commodities c ON c.id = p.commodity_id
"""


def price_rows(f, limit=25, offset=0):
    where, args = _filters(f)
    sql = f"""
    SELECT p.id, p.tahun, p.bulan, p.minggu, p.harga, p.status, p.market_id, p.commodity_id,
           m.nama AS pasar, c.nama AS komoditas, c.satuan, c.kategori_utama, c.varian, c.gambar,
           (SELECT p2.harga FROM price_data p2
             WHERE p2.market_id = p.market_id AND p2.commodity_id = p.commodity_id
               AND (p2.tahun*1000 + p2.bulan*10 + p2.minggu) < {KEY}
             ORDER BY p2.tahun DESC, p2.bulan DESC, p2.minggu DESC LIMIT 1) AS harga_sebelumnya
    {_FROM} {where}
    ORDER BY p.tahun DESC, p.bulan DESC, p.minggu DESC, c.nama, m.nama
    LIMIT %s OFFSET %s"""
    return query(sql, args + [limit, offset])


def count_rows(f):
    where, args = _filters(f)
    return query(f"SELECT COUNT(*) AS n {_FROM} {where}", args, one=True)["n"]


def latest_prices(periode):
    """Harga terbaru (<= periode) tiap pasar+komoditas -> {(market_id, commodity_id): row}.
    'periode' = (tahun, bulan, minggu)."""
    rows = query("""
        SELECT p.market_id, p.commodity_id, p.harga, p.tahun, p.bulan, p.minggu
        FROM price_data p
        JOIN (SELECT market_id, commodity_id, MAX(tahun*1000 + bulan*10 + minggu) AS mk
              FROM price_data WHERE (tahun*1000 + bulan*10 + minggu) <= %s
              GROUP BY market_id, commodity_id) x
          ON x.market_id = p.market_id AND x.commodity_id = p.commodity_id
         AND x.mk = (p.tahun*1000 + p.bulan*10 + p.minggu)""", (kunci(*periode),))
    return {(r["market_id"], r["commodity_id"]): r for r in rows}


def recompute_status(market_id, commodity_id):
    """Hitung ulang status satu rangkaian harga (pasar+komoditas) secara berurutan.
    Naik/Turun/Stabil = dibanding harga pada periode (minggu) pencatatan sebelumnya."""
    rows = query("""SELECT id, harga, status FROM price_data
                    WHERE market_id=%s AND commodity_id=%s
                    ORDER BY tahun, bulan, minggu""", (market_id, commodity_id))
    prev = None
    for r in rows:
        if prev is None or r["harga"] == prev:
            status = "Stabil"
        elif r["harga"] > prev:
            status = "Naik"
        else:
            status = "Turun"
        if status != r["status"]:
            execute("UPDATE price_data SET status=%s WHERE id=%s", (status, r["id"]))
        prev = r["harga"]


def log_sync(sumber, status, pesan, jumlah=0):
    execute("INSERT INTO sync_logs (sumber, status, pesan, jumlah_data) VALUES (%s,%s,%s,%s)",
            (sumber, status, pesan, jumlah))
