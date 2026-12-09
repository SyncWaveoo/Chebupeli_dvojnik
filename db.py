import sqlite3
import config

def connect():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = connect()
    with open(config.SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    with open(config.SEED_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()

def query(sql, params=()):
    conn = connect()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def execute(sql, params=()):
    conn = connect()
    conn.execute(sql, params)
    conn.commit()
    conn.close()

def пользователи_по_умолчанию():
    if query("SELECT id FROM app_user"):
        return
    import auth
    for логин, пароль, имя in [("lead", "lead123", "Руководитель"),
                               ("admin", "admin123", "Администратор")]:
        r = query("SELECT id FROM role WHERE name = ?", (имя,))[0]
        execute("INSERT INTO app_user (role_id, login, pass_hash) VALUES (?, ?, ?)",
                (r["id"], логин, auth.сделать_хэш(пароль)))