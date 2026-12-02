"""Buat atau reset akun admin:  python buat_admin.py"""
from werkzeug.security import generate_password_hash

from app import app
from db import execute, query

USERNAME = "admin"
PASSWORD = "admin123"

with app.app_context():
    ada = query("SELECT id FROM users WHERE username=%s", (USERNAME,), one=True)
    hash_baru = generate_password_hash(PASSWORD)
    if ada:
        execute("UPDATE users SET password_hash=%s WHERE id=%s", (hash_baru, ada["id"]))
        print("Password admin direset.")
    else:
        execute("INSERT INTO users (username, password_hash, nama) VALUES (%s,%s,%s)",
                (USERNAME, hash_baru, "Administrator"))
        print("Akun admin dibuat.")
    print(f"Silakan login dengan: {USERNAME} / {PASSWORD}")