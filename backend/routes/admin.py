from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from pymysql.err import IntegrityError

import ai
import models as m
from db import execute, get_db, query
from utils import MINGGU_MAX, kunci, label_periode, parse_periode, periode_sekarang

bp = Blueprint("admin", __name__)


@bp.before_request
def wajib_login():
    if not session.get("user_id"):
        flash("Silakan login terlebih dahulu.", "danger")
        return redirect(url_for("auth.login"))


@bp.route("/")
def index():
    stat = {
        "pasar": query("SELECT COUNT(*) n FROM markets", one=True)["n"],
        "komoditas": query("SELECT COUNT(*) n FROM commodities", one=True)["n"],
        "harga": query("SELECT COUNT(*) n FROM price_data", one=True)["n"],
        "terakhir": m.latest_period(),
        "anomali": len(ai.scan_anomali(8)),
    }
    logs = query("SELECT * FROM sync_logs ORDER BY id DESC LIMIT 10")
    return render_template("admin/index.html", stat=stat, logs=logs)


@bp.route("/anomali/")
def anomali():
    minggu = min(max(request.args.get("minggu", 8, type=int), 1), 52)
    return render_template("admin/anomali.html", rows=ai.scan_anomali(minggu), minggu=minggu)


# ---------- CRUD Master Data (pasar & komoditas) ----------
# Nama tabel/kolom hanya diambil dari whitelist ini (aman dari SQL injection).
MASTER = {
    "pasar": {"table": "markets", "fk": "market_id", "judul": "Pasar", "cols": ["nama", "kecamatan", "alamat"],
              "fields": [("nama", "Nama Pasar", True), ("kecamatan", "Kecamatan", False), ("alamat", "Alamat", False)]},
    "komoditas": {
        "table": "commodities", "fk": "commodity_id", "judul": "Komoditas",
        "cols": ["kategori_utama", "varian", "nama", "satuan"],
        "fields": [
            ("kategori_utama", "Kategori Utama (Nama Kartu Depan)", True),
            ("varian", "Varian / Merek (Nama Tab di Dalam Kartu)", True),
            ("nama", "Nama Lengkap Komoditas", True),
            ("satuan", "Satuan (kg, liter, ...)", True),
        ],
    },
}


def _cfg(jenis):
    if jenis not in MASTER:
        abort(404)
    return MASTER[jenis]


@bp.route("/<jenis>/")
def master_list(jenis):
    cfg = _cfg(jenis)
    q = request.args.get("q", "").strip()
    where = ""
    args = []
    if q:
        if jenis == "komoditas":
            where = "WHERE (t.nama LIKE %s OR t.kategori_utama LIKE %s OR t.varian LIKE %s)"
            args = [f"%{q}%", f"%{q}%", f"%{q}%"]
        elif jenis == "pasar":
            where = "WHERE (t.nama LIKE %s OR t.kecamatan LIKE %s OR t.alamat LIKE %s)"
            args = [f"%{q}%", f"%{q}%", f"%{q}%"]
        else:
            where = "WHERE t.nama LIKE %s"
            args = [f"%{q}%"]

    rows = query(f"""SELECT t.*, (SELECT COUNT(*) FROM price_data p WHERE p.{cfg['fk']} = t.id) AS jml_harga
                     FROM {cfg['table']} t {where} ORDER BY t.nama""", args)
    return render_template("admin/master_list.html", cfg=cfg, jenis=jenis, rows=rows, q=q)


def _master_form(jenis, row=None):
    cfg = _cfg(jenis)
    if request.method == "POST":
        data = {k: request.form.get(k, "").strip() for k, _, _ in cfg["fields"]}
        kosong = [lbl for k, lbl, wajib in cfg["fields"] if wajib and not data[k]]
        if kosong:
            flash("Wajib diisi: " + ", ".join(kosong), "danger")
        else:
            try:
                cols = [k for k, _, _ in cfg["fields"]]
                vals = [data[k] or None for k in cols]
                if row:
                    execute(f"UPDATE {cfg['table']} SET " + ",".join(f"{c}=%s" for c in cols) + " WHERE id=%s",
                            vals + [row["id"]])
                else:
                    execute(f"INSERT INTO {cfg['table']} ({','.join(cols)}) VALUES ({','.join(['%s'] * len(cols))})", vals)
                flash(f"Data {cfg['judul'].lower()} berhasil disimpan.", "success")
                return redirect(url_for("admin.master_list", jenis=jenis))
            except IntegrityError:
                flash(f"{cfg['judul']} dengan nama tersebut sudah ada.", "danger")
        row = {**(row or {}), **data}
    return render_template("admin/master_form.html", cfg=cfg, jenis=jenis, row=row or {})


@bp.route("/<jenis>/tambah", methods=["GET", "POST"])
def master_tambah(jenis):
    return _master_form(jenis)


@bp.route("/<jenis>/<int:id>/edit", methods=["GET", "POST"])
def master_edit(jenis, id):
    cfg = _cfg(jenis)
    row = query(f"SELECT * FROM {cfg['table']} WHERE id=%s", (id,), one=True) or abort(404)
    return _master_form(jenis, row)


@bp.route("/<jenis>/<int:id>/hapus", methods=["POST"])
def master_hapus(jenis, id):
    """Hapus pasar/komoditas beserta SEMUA data harga miliknya (satu transaksi)."""
    cfg = _cfg(jenis)
    row = query(f"SELECT * FROM {cfg['table']} WHERE id=%s", (id,), one=True) or abort(404)
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(f"DELETE FROM price_data WHERE {cfg['fk']}=%s", (id,))
            n = cur.rowcount
            cur.execute(f"DELETE FROM {cfg['table']} WHERE id=%s", (id,))
        db.commit()
    except Exception:
        db.rollback()
        raise
    m.log_sync("hapus-master", "sukses",
               f"{cfg['judul']} '{row['nama']}' dihapus beserta {n} data harga oleh {session['nama']}", n)
    flash(f"{cfg['judul']} '{row['nama']}' dihapus" + (f" beserta {n} data harganya." if n else "."), "success")
    return redirect(url_for("admin.master_list", jenis=jenis))


# ---------- Input Harga Mingguan ----------
def _periode_valid(tahun, bulan, minggu):
    """-> ((t,b,w), None) bila valid, atau (None, pesan_error)."""
    p = parse_periode(tahun, bulan, minggu)
    if not p:
        return None, "Periode (tahun, bulan, minggu) tidak valid."
    if (p[0], p[1]) > periode_sekarang()[:2]:      # semua minggu di bulan ini boleh; bulan depan ditolak
        return None, "Bulan tidak boleh di masa depan."
    return p, None


def _parse_price(form):
    errs, data = [], {}
    try:
        data["market_id"], data["commodity_id"] = int(form["market_id"]), int(form["commodity_id"])
    except (KeyError, ValueError):
        errs.append("Pasar dan komoditas wajib dipilih.")
    data["periode"], err = _periode_valid(form.get("tahun"), form.get("bulan"), form.get("minggu"))
    if err:
        errs.append(err)
    try:
        data["harga"] = Decimal(form.get("harga", "").strip())
        if data["harga"] <= 0 or data["harga"] > Decimal("99999999"):
            raise InvalidOperation
    except InvalidOperation:
        errs.append("Harga harus angka positif.")
    return data, errs


@bp.route("/harga/")
def harga_list():
    terbaru = m.latest_period()
    def_thn = terbaru["tahun"] if terbaru else None
    def_bln = terbaru["bulan"] if terbaru else None
    def_mgg = terbaru["minggu"] if terbaru else None

    filter_periode_disediakan = any(k in request.args for k in ("tahun", "bulan", "minggu"))
    if filter_periode_disediakan:
        bulan = request.args.get("bulan", type=int)
        minggu = request.args.get("minggu", type=int)
        f_thn = request.args.get("tahun", type=int)
        f_bln = bulan if bulan in range(1, 13) else None
        f_mgg = minggu if minggu in range(1, MINGGU_MAX + 1) else None
    else:
        # Otomatis mengikuti periode data terbaru yang ada di database
        f_thn = def_thn
        f_bln = def_bln
        f_mgg = def_mgg

    f = {
        "pasar": request.args.get("pasar", type=int),
        "komoditas": request.args.get("komoditas", type=int),
        "tahun": f_thn,
        "bulan": f_bln,
        "minggu": f_mgg,
    }
    rows = m.price_rows(f, limit=100)
    return render_template("admin/harga_list.html", rows=rows, f=f, markets=m.all_markets(),
                           commodities=m.all_commodities())


def _harga_form(row=None):
    sk = periode_sekarang()
    form = request.form if request.method == "POST" else (row or {"tahun": sk[0], "bulan": sk[1], "minggu": sk[2]})
    anomali = None
    if request.method == "POST":
        data, errs = _parse_price(request.form)
        if errs:
            for e in errs:
                flash(e, "danger")
        else:
            # AI: cek kewajaran harga dibanding riwayat sebelumnya
            cek = ai.cek_anomali(data["market_id"], data["commodity_id"], data["periode"], data["harga"])
            if cek and cek["anomali"] and request.form.get("konfirmasi") != "1":
                anomali = cek   # tahan penyimpanan, minta konfirmasi admin
            else:
                try:
                    if row:
                        execute("""UPDATE price_data SET market_id=%s, commodity_id=%s,
                                   tahun=%s, bulan=%s, minggu=%s, harga=%s WHERE id=%s""",
                                (data["market_id"], data["commodity_id"], *data["periode"], data["harga"], row["id"]))
                        m.recompute_status(row["market_id"], row["commodity_id"])
                    else:
                        execute("""INSERT INTO price_data (market_id, commodity_id, tahun, bulan, minggu, harga, status, created_by)
                                   VALUES (%s,%s,%s,%s,%s,%s,'Stabil',%s)""",
                                (data["market_id"], data["commodity_id"], *data["periode"], data["harga"], session["user_id"]))
                    m.recompute_status(data["market_id"], data["commodity_id"])
                    m.log_sync("manual", "sukses", f"Harga {'diubah' if row else 'ditambah'} oleh {session['nama']}", 1)
                    if cek and cek["anomali"]:
                        m.log_sync("ai-anomali", "peringatan",
                                   f"Harga {cek['arah']} {abs(cek['deviasi_persen'])}% dari perkiraan, dikonfirmasi {session['nama']}", 1)
                    flash("Harga berhasil disimpan. Status dihitung otomatis.", "success")
                    return redirect(url_for("admin.harga_list"))
                except IntegrityError as e:
                    if e.args[0] == 1062:
                        pesan_log = "Input ditolak: Data harga untuk pasar, komoditas, dan periode tersebut sudah ada (duplikat)"
                        flash("Harga untuk pasar, komoditas, dan minggu tersebut sudah ada.", "danger")
                    else:
                        pesan_log = f"Input ditolak: {e.args[1]}"
                        flash("Data pasar/komoditas tidak valid.", "danger")
                    m.log_sync("manual", "gagal", pesan_log, 0)
    return render_template("admin/harga_form.html", form=form, row=row, anomali=anomali,
                           markets=m.all_markets(), commodities=m.all_commodities(),
                           commodities_by_kat=m.commodities_by_main_category())


@bp.route("/harga/tambah", methods=["GET", "POST"])
def harga_tambah():
    return _harga_form()


@bp.route("/harga/<int:id>/edit", methods=["GET", "POST"])
def harga_edit(id):
    row = query("SELECT * FROM price_data WHERE id=%s", (id,), one=True) or abort(404)
    return _harga_form(row)


@bp.route("/harga/<int:id>/hapus", methods=["POST"])
def harga_hapus(id):
    row = query("SELECT * FROM price_data WHERE id=%s", (id,), one=True) or abort(404)
    execute("DELETE FROM price_data WHERE id=%s", (id,))
    m.recompute_status(row["market_id"], row["commodity_id"])
    flash("Data harga dihapus.", "success")
    return redirect(url_for("admin.harga_list"))


@bp.route("/harga/hapus-massal", methods=["POST"])
def harga_hapus_massal():
    ids = request.form.getlist("ids")
    int_ids = []
    for x in ids:
        try:
            int_ids.append(int(x))
        except ValueError:
            pass

    if not int_ids:
        flash("Tidak ada data yang dipilih untuk dihapus.", "warning")
        return redirect(url_for("admin.harga_list"))

    format_strings = ",".join(["%s"] * len(int_ids))
    rows = query(f"SELECT DISTINCT market_id, commodity_id FROM price_data WHERE id IN ({format_strings})", int_ids)
    execute(f"DELETE FROM price_data WHERE id IN ({format_strings})", int_ids)

    for r in rows:
        m.recompute_status(r["market_id"], r["commodity_id"])

    m.log_sync("manual", "sukses", f"{len(int_ids)} data harga dihapus oleh {session.get('nama', 'Admin')}", len(int_ids))
    flash(f"{len(int_ids)} data harga berhasil dihapus.", "success")
    ref = request.headers.get("Referer")
    return redirect(ref or url_for("admin.harga_list"))
# ---------- Input Cepat: semua pasar x semua komoditas, satu minggu, satu tombol simpan ----------
@bp.route("/harga/massal", methods=["GET", "POST"])
def harga_massal():
    markets, commodities = m.all_markets(), m.all_commodities()
    src = request.form if request.method == "POST" else request.args
    per = parse_periode(src.get("tahun"), src.get("bulan"), src.get("minggu")) or periode_sekarang()

    # Isian awal tiap sel = harga terakhir (<= periode) -> admin cukup mengubah yang berubah
    terakhir = m.latest_prices(per)
    asal, sudah = {}, set()
    for mk in markets:
        for c in commodities:
            k = f"{mk['id']}_{c['id']}"
            t = terakhir.get((mk["id"], c["id"]))
            asal[k] = f"{t['harga']:.0f}" if t else ""
            if t and (t["tahun"], t["bulan"], t["minggu"]) == per:
                sudah.add(k)                       # sudah tersimpan untuk minggu ini
    nilai, anomali = dict(asal), {}

    if request.method == "POST":
        if sudah:
            flash(f"Data harga untuk {label_periode(per)} sudah pernah diinput ({len(sudah)} data tersimpan). Form input massal tidak dapat menyimpan ulang periode yang sudah ada.", "danger")
            return redirect(url_for("admin.harga_massal", tahun=per[0], bulan=per[1], minggu=per[2]))

        errs, data = [], {}
        _, err = _periode_valid(*per)
        if err:
            errs.append(err)
        for mk in markets:
            for c in commodities:
                k = f"{mk['id']}_{c['id']}"
                raw = request.form.get(f"h_{k}", "").strip()
                nilai[k] = raw
                if not raw:
                    continue                       # kosong = tidak ada data minggu itu
                try:
                    h = Decimal(raw)
                    if h <= 0 or h > Decimal("99999999"):
                        raise InvalidOperation
                    data[(mk["id"], c["id"], k)] = h
                except InvalidOperation:
                    errs.append(f"Harga {c['nama']} di {mk['nama']} harus berupa angka positif.")
        if not data and not errs:
            errs.append("Belum ada harga yang diisi.")

        if errs:
            for e in errs:
                flash(e, "danger")
        else:
            for (mid, cid, k), h in data.items():  # AI hanya mengecek harga yang diubah
                if nilai[k] != asal[k]:
                    cek = ai.cek_anomali(mid, cid, per, h)
                    if cek and cek["anomali"]:
                        anomali[k] = cek
            if not anomali or request.form.get("konfirmasi") == "1":
                db = get_db()
                try:
                    with db.cursor() as cur:
                        cur.executemany(
                            """INSERT INTO price_data (market_id, commodity_id, tahun, bulan, minggu, harga, status, created_by)
                               VALUES (%s,%s,%s,%s,%s,%s,'Stabil',%s)
                               ON DUPLICATE KEY UPDATE harga=VALUES(harga), created_by=VALUES(created_by)""",
                            [(mid, cid, *per, h, session["user_id"]) for (mid, cid, k), h in data.items()])
                    db.commit()                    # semua tersimpan atau tidak sama sekali
                except Exception:
                    db.rollback()
                    raise
                for mid, cid, k in data:
                    m.recompute_status(mid, cid)
                m.log_sync("manual-cepat", "sukses",
                           f"{len(data)} harga ({label_periode(per)}) disimpan oleh {session['nama']}", len(data))
                if anomali:
                    m.log_sync("ai-anomali", "peringatan",
                               f"{len(anomali)} harga anomali dikonfirmasi {session['nama']}", len(anomali))
                flash(f"{len(data)} harga untuk {label_periode(per)} berhasil disimpan.", "success")
                return redirect(url_for("admin.harga_massal", tahun=per[0], bulan=per[1], minggu=per[2]))

    return render_template("admin/harga_massal.html", markets=markets, commodities=commodities,
                           periode=per, nilai=nilai, asal=asal, sudah=sudah, anomali=anomali)