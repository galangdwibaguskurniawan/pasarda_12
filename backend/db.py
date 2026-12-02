"""Koneksi database MySQL (PyMySQL) + helper query."""
import pymysql
from pymysql.cursors import DictCursor
from flask import g, current_app


def get_db():
    if "db" not in g:
        c = current_app.config
        g.db = pymysql.connect(
            host=c["DB_HOST"], port=c["DB_PORT"], user=c["DB_USER"],
            password=c["DB_PASSWORD"], database=c["DB_NAME"],
            charset="utf8mb4", cursorclass=DictCursor, autocommit=False,
        )
    else:
        try:
            g.db.ping()
        except Exception:
            c = current_app.config
            g.db = pymysql.connect(
                host=c["DB_HOST"], port=c["DB_PORT"], user=c["DB_USER"],
                password=c["DB_PASSWORD"], database=c["DB_NAME"],
                charset="utf8mb4", cursorclass=DictCursor, autocommit=False,
            )
    return g.db


def close_db(_=None):
    try:
        from flask import has_app_context
        if has_app_context():
            db = g.pop("db", None)
            if db is not None:
                try:
                    db.close()
                except Exception:
                    pass
    except Exception:
        pass


def query(sql, args=None, one=False):
    with get_db().cursor() as cur:
        cur.execute(sql, args or ())
        return cur.fetchone() if one else cur.fetchall()


def execute(sql, args=None):
    """INSERT/UPDATE/DELETE dengan commit otomatis. Mengembalikan lastrowid."""
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(sql, args or ())
            last_id = cur.lastrowid
        db.commit()
        return last_id
    except Exception:
        db.rollback()
        raise


def init_app(app):
    app.teardown_appcontext(close_db)
