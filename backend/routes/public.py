import math
import re
from decimal import Decimal

from flask import Blueprint, current_app, jsonify, render_template, request

import ai
import models as m
from db import query
from utils import (MINGGU_MAX, dari_indeks, ke_indeks, kunci, label_chart, label_pendek,
                   parse_periode, periode_sekarang, foto_komoditas)

bp = Blueprint("public", __name__)


def _int_atau_none(nama, rentang):
    """Ambil parameter int dari URL; None bila kosong / di luar rentang."""
    v = request.args.get(nama, type=int)
    return v if v is not None and v in rentang else None


def _periode_form(default):
    """Periode dari ?tahun=&bulan=&minggu= ; bila tidak valid pakai 'default' (tuple)."""
    return parse_periode(request.args.get("tahun"), request.args.get("bulan"),
                         request.args.get("minggu")) or default


def _periode_terbaru():
    t = m.latest_period()
    return (t["tahun"], t["bulan"], t["minggu"]) if t else periode_sekarang()


@bp.route("/")
def dashboard():
    tersedia = m.periode_tersedia()
    terbaru = m.latest_period()
    sekarang = periode_sekarang()

    tahun = request.args.get("tahun", type=int)
    bulan = _int_atau_none("bulan", range(1, 13))
    minggu = _int_atau_none("minggu", range(1, MINGGU_MAX + 1))

    if not (tahun or bulan or minggu) and terbaru:
        # Tanpa pilihan: langsung tampilkan periode terbaru yang ada datanya
        tahun, bulan, minggu = terbaru["tahun"], terbaru["bulan"], terbaru["minggu"]
    else:
        tahun = tahun or (terbaru["tahun"] if terbaru else sekarang[0])
        if not bulan:   # klik tahun -> bulan terakhir yang ada datanya
            ada = sorted(b for t, b, w in tersedia if t == tahun)
            bulan = ada[-1] if ada else (sekarang[1] if tahun == sekarang[0] else 1)
        if not minggu:  # klik bulan -> minggu terakhir yang ada datanya
            ada = sorted(w for t, b, w in tersedia if t == tahun and b == bulan)
            minggu = ada[-1] if ada else None

    rows = m.price_rows({"tahun": tahun, "bulan": bulan, "minggu": minggu}, limit=1000) if minggu else []

    all_comms = m.all_commodities()
    rows_by_cid = {}
    hitung = {"Naik": 0, "Turun": 0, "Stabil": 0}
    for r in rows:
        hitung[r["status"]] += 1
        rows_by_cid.setdefault(r["commodity_id"], []).append(r)

    # Kelompokkan komoditas berdasarkan kategori_utama
    kategori_map = {}
    for c in all_comms:
        kat = c.get("kategori_utama") or c["nama"]
        kategori_map.setdefault(kat, []).append(c)

    kategori_ringkasan = []
    for kat, var_list in kategori_map.items():
        slug = re.sub(r"[^a-z0-9]+", "-", kat.lower()).strip("-")
        kat_foto = foto_komoditas(kat, None, kat)
        # Jika belum ada foto khusus kategori utama, gunakan foto varian pertama yang ada fotonya
        if not kat_foto:
            for v in var_list:
                vf = foto_komoditas(v["nama"], v.get("gambar"), kat, v.get("varian"))
                if vf:
                    kat_foto = vf
                    break

        kat_info = {
            "kategori": kat,
            "slug": slug,
            "foto": kat_foto,
            "satuan": var_list[0]["satuan"] if var_list else "kg",
            "varian_count": len(var_list),
            "varian_ada_harga": 0,
            "varian_list": [],
            "all_prices": [],
            "status": "Stabil",
            "termurah": "-",
            "min": None,
            "max": None,
            "avg": None,
        }
        for v in var_list:
            v_rows = rows_by_cid.get(v["id"], [])
            v_info = {
                "id": v["id"],
                "nama": v["nama"],
                "varian": v["varian"] or v["nama"],
                "satuan": v["satuan"],
                "foto": foto_komoditas(v["nama"], v.get("gambar"), kat, v.get("varian")),
                "has_data": len(v_rows) > 0,
                "rows": v_rows,
                "naik": sum(1 for x in v_rows if x["status"] == "Naik"),
                "turun": sum(1 for x in v_rows if x["status"] == "Turun"),
            }
            if v_rows:
                kat_info["varian_ada_harga"] += 1
                hs = [x["harga"] for x in v_rows]
                v_info["min"] = min(hs)
                v_info["max"] = max(hs)
                v_info["avg"] = sum(hs) / len(hs)
                v_info["termurah"] = ", ".join(x["pasar"] for x in v_rows if x["harga"] == v_info["min"])
                v_info["status"] = "Naik" if v_info["naik"] > v_info["turun"] else ("Turun" if v_info["turun"] > v_info["naik"] else "Stabil")
                kat_info["all_prices"].extend(hs)
            else:
                v_info["min"] = None
                v_info["max"] = None
                v_info["avg"] = None
                v_info["termurah"] = "-"
                v_info["status"] = "Belum ada data"

            kat_info["varian_list"].append(v_info)

        if kat_info["all_prices"]:
            kat_info["min"] = min(kat_info["all_prices"])
            kat_info["max"] = max(kat_info["all_prices"])
            kat_info["avg"] = sum(kat_info["all_prices"]) / len(kat_info["all_prices"])
            all_statuses = [x["status"] for x in kat_info["varian_list"] if x["has_data"]]
            n_naik = all_statuses.count("Naik")
            n_turun = all_statuses.count("Turun")
            kat_info["status"] = "Naik" if n_naik > n_turun else ("Turun" if n_turun > n_naik else "Stabil")
            termurah_set = set()
            for v in kat_info["varian_list"]:
                if v["has_data"]:
                    for x in v["rows"]:
                        if x["harga"] == kat_info["min"]:
                            termurah_set.add(x["pasar"])
            kat_info["termurah"] = ", ".join(sorted(termurah_set)) if termurah_set else "-"

        kategori_ringkasan.append(kat_info)

    map_periode = {}
    for t, b, w in sorted(tersedia):
        map_periode.setdefault(str(t), {}).setdefault(str(b), []).append(w)

    daftar_tahun = sorted({t for t, _, _ in tersedia} | {sekarang[0], tahun})
    return render_template(
        "public/dashboard.html", tahun=tahun, bulan=bulan, minggu=minggu,
        periode=(tahun, bulan, minggu) if minggu else None,
        sekarang=sekarang, daftar_tahun=daftar_tahun,
        bulan_ada={b for t, b, w in tersedia if t == tahun},
        minggu_ada={w for t, b, w in tersedia if t == tahun and b == bulan},
        map_periode=map_periode,
        rows=rows, hitung=hitung, kategori_ringkasan=kategori_ringkasan)


@bp.route("/harga")
def harga():
    terbaru = _periode_terbaru()
    filter_periode_disediakan = any(k in request.args for k in ("tahun", "bulan", "minggu"))

    if filter_periode_disediakan:
        tahun = request.args.get("tahun", type=int)
        bulan = _int_atau_none("bulan", range(1, 13))
        minggu = _int_atau_none("minggu", range(1, MINGGU_MAX + 1))
    else:
        # Otomatis mengikuti periode data terbaru yang tercatat di database
        tahun, bulan, minggu = terbaru

    f = {
        "pasar": request.args.get("pasar", type=int),
        "komoditas": request.args.get("komoditas", type=int),
        "tahun": tahun,
        "bulan": bulan,
        "minggu": minggu,
        "q": request.args.get("q", "").strip(),
    }
    per = current_app.config["PER_PAGE"]
    total = m.count_rows(f)
    pages = max(1, math.ceil(total / per))
    page = min(max(request.args.get("page", 1, type=int), 1), pages)
    rows = m.price_rows(f, per, (page - 1) * per)
    args = {k: v for k, v in request.args.items() if k != "page" and v}
    if not filter_periode_disediakan:
        if tahun:
            args["tahun"] = tahun
        if bulan:
            args["bulan"] = bulan
        if minggu:
            args["minggu"] = minggu

    return render_template("public/harga.html", rows=rows, total=total, page=page, pages=pages,
                           args=args, f=f, markets=m.all_markets(), commodities=m.all_commodities())


@bp.route("/bandingkan")
def bandingkan():
    markets, commodities = m.all_markets(), m.all_commodities()
    commodities_by_kat = m.commodities_by_main_category()
    kids = request.args.getlist("komoditas", type=int)
    if not kids and request.args.get("komoditas"):
        try:
            kids = [int(request.args.get("komoditas"))]
        except ValueError:
            kids = []

    mids = request.args.getlist("pasar", type=int)
    periode = _periode_form(_periode_terbaru())
    hasil = error = None
    pasar_terpilih = []

    if request.args:
        if not kids:
            error = "Pilih minimal 1 komoditas untuk dibandingkan."
        elif len(mids) < 2:
            error = "Pilih minimal 2 pasar untuk dibandingkan."
        else:
            pasar_terpilih = [mk for mk in markets if mk["id"] in mids]
            lp = m.latest_prices(periode)
            hasil = []
            for cid in kids:
                c = next((x for x in commodities if x["id"] == cid), None)
                if not c:
                    continue
                harga_pasar = []
                for mk in pasar_terpilih:
                    r = lp.get((mk["id"], cid))
                    harga_pasar.append({
                        "pasar_id": mk["id"],
                        "pasar": mk["nama"],
                        "harga": r["harga"] if r else None,
                        "periode": r,
                    })
                valid_hrg = [hp for hp in harga_pasar if hp["harga"] is not None]
                termurah = min(valid_hrg, key=lambda x: x["harga"]) if valid_hrg else None
                for hp in harga_pasar:
                    hp["is_termurah"] = (termurah is not None and hp["harga"] == termurah["harga"])

                hasil.append({
                    "komoditas": c,
                    "harga_pasar": harga_pasar,
                    "termurah": termurah,
                })

    return render_template("public/bandingkan.html", markets=markets, commodities=commodities,
                           commodities_by_kat=commodities_by_kat,
                           kids=kids, mids=mids, periode=periode,
                           pasar_terpilih=pasar_terpilih, hasil=hasil, error=error)


@bp.route("/grafik")
def grafik():
    return render_template("public/grafik.html", markets=m.all_markets(),
                           commodities=m.all_commodities())


@bp.route("/api/tren")
def api_tren():
    kid = request.args.get("komoditas", type=int)
    mids = request.args.getlist("pasar", type=int)
    rentang = min(max(request.args.get("rentang", 12, type=int), 2), 104)   # jumlah minggu
    terbaru = m.latest_period()
    if not kid or not terbaru:
        return jsonify({"labels": [], "datasets": []})

    awal = ke_indeks(terbaru["tahun"], terbaru["bulan"], terbaru["minggu"]) - rentang + 1
    sql = """SELECT p.tahun, p.bulan, p.minggu, p.harga, m.nama AS pasar FROM price_data p
             JOIN markets m ON m.id = p.market_id
             WHERE p.commodity_id=%s AND (p.tahun*1000 + p.bulan*10 + p.minggu) >= %s"""
    args = [kid, kunci(*dari_indeks(max(awal, 0)))]
    if mids:
        sql += " AND p.market_id IN (" + ",".join(["%s"] * len(mids)) + ")"
        args += mids
    rows = query(sql + " ORDER BY p.tahun, p.bulan, p.minggu", args)

    periode = sorted({(r["tahun"], r["bulan"], r["minggu"]) for r in rows})
    per_pasar = {}
    for r in rows:
        per_pasar.setdefault(r["pasar"], {})[(r["tahun"], r["bulan"], r["minggu"])] = float(r["harga"])
    datasets = [{"label": nama, "data": [seri.get(p) for p in periode]} for nama, seri in per_pasar.items()]
    return jsonify({"labels": [label_chart(p) for p in periode], "datasets": datasets})


@bp.route("/simulasi")
def simulasi():
    commodities, markets = m.all_commodities(), m.all_markets()
    periode = _periode_form(_periode_terbaru())

    qty, items = {}, []
    for c in commodities:
        raw = request.args.get(f"qty_{c['id']}", "").strip().replace(",", ".")
        try:
            q = Decimal(raw) if raw else Decimal(0)
        except Exception:
            q = Decimal(0)
        if q < 0:
            q = Decimal(0)
        qty[c["id"]] = raw
        if q > 0:
            items.append((c, q))

    hasil = rekomendasi = None
    if items:
        lp = m.latest_prices(periode)
        hasil = []
        for mk in markets:
            total, lengkap, detail = Decimal(0), True, []
            for c, q in items:
                r = lp.get((mk["id"], c["id"]))
                if r:
                    sub = r["harga"] * q
                    total += sub
                    detail.append((c, q, r["harga"], sub))
                else:
                    lengkap = False
                    detail.append((c, q, None, None))
            hasil.append({"pasar": mk["nama"], "total": total, "lengkap": lengkap, "detail": detail})
        lengkap_list = [h for h in hasil if h["lengkap"]]
        rekomendasi = min(lengkap_list, key=lambda h: h["total"]) if lengkap_list else None
        hasil.sort(key=lambda h: (not h["lengkap"], h["total"]))
    return render_template("public/simulasi.html", commodities=commodities,
                           commodities_by_kat=m.commodities_by_main_category(),
                           qty=qty, periode=periode,
                           hasil=hasil, rekomendasi=rekomendasi)


@bp.route("/prediksi")
def prediksi():
    """Halaman Prediksi AI + ringkasan tren 4 minggu untuk semua komoditas."""
    ringkasan = []
    for c in m.all_commodities():
        p = ai.prediksi(ai.ambil_seri(c["id"]))
        if p:
            ringkasan.append({"komoditas": c["nama"], "satuan": c["satuan"], **p["ringkasan"]})
    return render_template("public/prediksi.html", markets=m.all_markets(),
                           commodities=m.all_commodities(), ringkasan=ringkasan)


@bp.route("/api/prediksi")
def api_prediksi():
    kid = request.args.get("komoditas", type=int)
    pid = request.args.get("pasar", type=int)
    if not kid:
        return jsonify(ok=False, pesan="Pilih komoditas terlebih dahulu.")
    p = ai.prediksi(ai.ambil_seri(kid, pid))
    if not p:
        return jsonify(ok=False, pesan=f"Riwayat data belum cukup (minimal {ai.MIN_N} minggu pencatatan).")

    lbl = lambda i: label_chart(dari_indeks(i))
    nh, nf = len(p["hist_idx"]), len(p["idx"])
    return jsonify(
        ok=True,
        labels=[lbl(i) for i in p["hist_idx"]] + [lbl(i) for i in p["idx"]],
        aktual=p["hist_harga"] + [None] * nf,
        prediksi=[None] * (nh - 1) + [p["fitted_terakhir"]] + p["harga"],
        atas=[None] * nh + p["atas"],
        bawah=[None] * nh + p["bawah"],
        tabel=[{"periode": label_pendek(dari_indeks(i)), "harga": h, "bawah": b, "atas": a}
               for i, h, b, a in zip(p["idx"], p["harga"], p["bawah"], p["atas"])],
        ringkasan={**p["ringkasan"], "periode_terakhir": label_pendek(dari_indeks(p["ringkasan"]["idx_terakhir"]))},
    )
