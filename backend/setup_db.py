"""Buat ulang database dari nol memakai schema.sql:   python setup_db.py
Memakai pengaturan koneksi yang sama dengan aplikasi (config.py), jadi sekaligus
membuktikan Flask bisa terhubung ke MySQL Laragon."""
import sys

import pymysql

from config import Config


def pisah_statement(sql):
    baris = [b for b in sql.splitlines() if not b.strip().startswith("--")]
    return [s.strip() for s in "\n".join(baris).split(";") if s.strip()]


def main():
    print(f"Server MySQL : {Config.DB_HOST}:{Config.DB_PORT} (user: {Config.DB_USER})")
    print(f"Database     : {Config.DB_NAME}")
    jawab = input("PERINGATAN: database ini akan DIHAPUS lalu dibuat ulang. Ketik YA untuk lanjut: ")
    if jawab.strip().upper() != "YA":
        print("Dibatalkan.")
        return

    try:
        conn = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                               password=Config.DB_PASSWORD, charset="utf8mb4", autocommit=True)
    except pymysql.err.OperationalError as e:
        print(f"\nGAGAL terhubung ke MySQL: {e}\n"
              "Pastikan MySQL di Laragon sudah Start, dan cek DB_PASSWORD / DB_PORT di config.py.")
        sys.exit(1)

    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{Config.DB_NAME}`")
        print("- database lama dihapus")
        with open("schema.sql", encoding="utf-8") as f:
            statements = pisah_statement(f.read())
        for stmt in statements:
            cur.execute(stmt)
        print(f"- schema.sql dijalankan ({len(statements)} perintah)")

        cur.execute(f"USE `{Config.DB_NAME}`")
        cur.execute("SHOW TABLES")
        tabel = [list(r)[0] if not isinstance(r, dict) else list(r.values())[0] for r in cur.fetchall()]
        print("- tabel:", ", ".join(tabel))
        cur.execute("SHOW COLUMNS FROM markets")
        print("- kolom markets:", ", ".join(r[0] for r in cur.fetchall()))
        cur.execute("SELECT COUNT(*) FROM markets")
        print("- jumlah pasar:", cur.fetchone()[0])
    conn.close()
    print("\nSELESAI. Sekarang jalankan:  python seed.py")


if __name__ == "__main__":
    main()
