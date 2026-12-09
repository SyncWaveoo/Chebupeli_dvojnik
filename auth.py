"""Серверная авторизация: PBKDF2-SHA256 с солью, роль в сессии Flask."""
import hashlib, os
from functools import wraps
from flask import session, abort, redirect, url_for, request
import db

ИТЕРАЦИИ = 200_000
ПРАВА = {
    "Гость":        {"смотреть"},
    "Руководитель": {"смотреть", "сценарии", "меры", "прогон"},
    "Администратор":{"смотреть", "сценарии", "меры", "прогон", "наборы"},
}

def сделать_хэш(пароль):
    соль = os.urandom(16)
    ключ = hashlib.pbkdf2_hmac("sha256", пароль.encode("utf-8"), соль, ИТЕРАЦИИ)
    return "pbkdf2$%s$%s" % (соль.hex(), ключ.hex())

def сверить(пароль, запись):
    try:
        _, соль, ключ = запись.split("$")
        расчёт = hashlib.pbkdf2_hmac("sha256", пароль.encode("utf-8"),
                                    bytes.fromhex(соль), ИТЕРАЦИИ)
        return расчёт.hex() == ключ
    except Exception:
        return False

def роль():
    return session.get("роль", "Гость")

def можно(право):
    return право in ПРАВА.get(роль(), set())

def входит(логин, пароль):
    строки = db.query("SELECT u.pass_hash, r.name AS роль FROM app_user u "
                      "JOIN role r ON r.id = u.role_id WHERE u.login = ?", (логин,))
    if not строки or not сверить(пароль, строки[0]["pass_hash"]):
        return False
    session["логин"] = логин
    session["роль"] = строки[0]["роль"]
    return True

def зарегистрировать(логин, пароль, имя_роли="Руководитель"):
    if db.query("SELECT id FROM app_user WHERE login = ?", (логин,)):
        return "Логин уже занят"
    if len(логин) < 3 or len(пароль) < 6:
        return "Логин от 3 символов, пароль от 6"
    r = db.query("SELECT id FROM role WHERE name = ?", (имя_роли,))
    if not r:
        return "Неизвестная роль"
    db.execute("INSERT INTO app_user (role_id, login, pass_hash) VALUES (?, ?, ?)",
               (r[0]["id"], логин, сделать_хэш(пароль)))
    session["логин"] = логин
    session["роль"] = имя_роли
    return None

def требует(право):
    def обёртка(ф):
        @wraps(ф)
        def проверка(*а, **кв):
            if not можно(право):
                if request.method == "POST":
                    abort(403)
                return redirect(url_for("vhod", nazad=request.path))
            return ф(*а, **кв)
        return проверка
    return обёртка