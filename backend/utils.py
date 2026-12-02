"""Helper umum: format rupiah & seluruh logika periode mingguan (tahun-bulan-minggu).

Periode TIDAK memakai tanggal. Satu bulan dibagi menjadi MINGGU_MAX minggu
(Minggu 1, Minggu 2, ...). Ubah MINGGU_MAX menjadi 5 bila ingin 5 minggu per bulan.
"""
import os
import re
from datetime import date
from flask import current_app
from config_gambar import FOTO_KARTU_UTAMA, FOTO_VARIAN

MINGGU_MAX = 4

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
         "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
BULAN_PENDEK = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
                "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def rupiah(value):
    if value is None:
        return "-"
    return "Rp " + f"{value:,.0f}".replace(",", ".")


# ---------- Periode ----------
def minggu_ke(d):
    """Minggu ke berapa (1..MINGGU_MAX) untuk sebuah tanggal. Hanya dipakai sebagai
    saran awal 'minggu ini' di form admin; data tetap disimpan tanpa tanggal."""
    return min((d.day - 1) // 7 + 1, MINGGU_MAX)


def periode_sekarang(d=None):
    d = d or date.today()
    return (d.year, d.month, minggu_ke(d))


def kunci(tahun, bulan, minggu):
    """Angka pengurut periode. Sama dengan ekspresi SQL: tahun*1000 + bulan*10 + minggu."""
    return tahun * 1000 + bulan * 10 + minggu


def ke_indeks(tahun, bulan, minggu):
    """Nomor urut minggu berurutan (dipakai model AI sebagai sumbu waktu)."""
    return (tahun * 12 + bulan - 1) * MINGGU_MAX + (minggu - 1)


def dari_indeks(i):
    bw, w = divmod(i, MINGGU_MAX)
    t, b = divmod(bw, 12)
    return t, b + 1, w + 1


def parse_periode(tahun, bulan, minggu):
    """Validasi -> (tahun, bulan, minggu) atau None."""
    try:
        t, b, w = int(tahun), int(bulan), int(minggu)
    except (TypeError, ValueError):
        return None
    if 2000 <= t <= 2100 and 1 <= b <= 12 and 1 <= w <= MINGGU_MAX:
        return (t, b, w)
    return None


def _unpack(p):
    if p is None:
        return None
    if isinstance(p, (tuple, list)):
        return tuple(p)
    return (p["tahun"], p["bulan"], p["minggu"])


def label_periode(p):
    """'Minggu 1 Oktober 2026'"""
    p = _unpack(p)
    return "-" if not p else f"Minggu {p[2]} {BULAN[p[1] - 1]} {p[0]}"


def label_pendek(p):
    """'Minggu 1 Okt 2026'"""
    p = _unpack(p)
    return "-" if not p else f"Minggu {p[2]} {BULAN_PENDEK[p[1] - 1]} {p[0]}"


def label_chart(p):
    """'M1 Okt 26' (ringkas, untuk sumbu grafik)"""
    p = _unpack(p)
    return "-" if not p else f"M{p[2]} {BULAN_PENDEK[p[1] - 1]} {p[0] % 100:02d}"


def tahun_opsi(pilihan=None):
    """Daftar tahun untuk <select>: 4 tahun terakhir s.d. tahun ini (+ tahun terpilih)."""
    sekarang = date.today().year
    ys = set(range(sekarang - 4, sekarang + 1))
    try:
        ys.add(int(pilihan))
    except (TypeError, ValueError):
        pass
    return sorted(ys)
def _normalisasi_path_foto(nama_file):
    """Pastikan path berformat 'img/komoditas/<nama_file>' dan file fisiknya ada."""
    if not nama_file:
        return None
    nama_bersih = str(nama_file).strip().replace("\\", "/")
    if nama_bersih.startswith("img/komoditas/"):
        rel_path = nama_bersih
    elif nama_bersih.startswith("/img/komoditas/"):
        rel_path = nama_bersih[1:]
    else:
        rel_path = f"img/komoditas/{nama_bersih}"

    full_path = os.path.join(current_app.static_folder, rel_path)
    if os.path.exists(full_path):
        return rel_path

    # Toleransi perbedaan ekstensi (.jpg vs .jpeg vs .png dll)
    base, _ = os.path.splitext(rel_path)
    for alt_ext in (".jpg", ".jpeg", ".png", ".webp"):
        alt_path = base + alt_ext
        if os.path.exists(os.path.join(current_app.static_folder, alt_path)):
            return alt_path

    return None


def foto_komoditas(nama, gambar=None, kategori_utama=None, varian=None):
    """Cari foto komoditas di static/img/komoditas/.
    Prioritas:
    1. Konfigurasi langsung di config_gambar.py (FOTO_VARIAN atau FOTO_KARTU_UTAMA).
    2. File foto yang cocok persis dengan nama varian / komoditas.
    3. Nilai kolom 'gambar' dari database jika file ada.
    4. Slug dari 'nama' komoditas.
    5. Konfigurasi kartu utama / slug kategori_utama sebagai fallback.
    """
    kandidat = []
    if varian:
        kandidat.append(varian)
    if nama:
        kandidat.append(nama)

    # 1. Cek di kamus FOTO_VARIAN
    for k in kandidat:
        if k in FOTO_VARIAN:
            p = _normalisasi_path_foto(FOTO_VARIAN[k])
            if p:
                return p

    # Khusus untuk Kartu Utama (jika nama sama dengan kategori_utama atau dipanggil untuk kategori)
    if kategori_utama and (nama == kategori_utama or not nama):
        if kategori_utama in FOTO_KARTU_UTAMA:
            p = _normalisasi_path_foto(FOTO_KARTU_UTAMA[kategori_utama])
            if p:
                return p

    # 2. Cek apakah ada file yang sesuai slug varian / nama komoditas
    for k in kandidat:
        slug = re.sub(r"[^a-z0-9]+", "-", k.lower()).strip("-")
        for ext in ("jpg", "jpeg", "png", "webp"):
            p = _normalisasi_path_foto(f"{slug}.{ext}")
            if p:
                return p

    # 3. Cek kolom database 'gambar'
    if gambar:
        p = _normalisasi_path_foto(gambar)
        if p:
            return p

    # 4. Fallback ke kartu utama
    if kategori_utama:
        if kategori_utama in FOTO_KARTU_UTAMA:
            p = _normalisasi_path_foto(FOTO_KARTU_UTAMA[kategori_utama])
            if p:
                return p
        kat_slug = re.sub(r"[^a-z0-9]+", "-", kategori_utama.lower()).strip("-")
        for ext in ("jpg", "jpeg", "png", "webp"):
            p = _normalisasi_path_foto(f"{kat_slug}.{ext}")
            if p:
                return p

    return None
