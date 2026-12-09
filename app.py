from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import db, bridge, calc, config
import analiz
import auth, podbor

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
db.init_db()
db.пользователи_по_умолчанию()

СОСТОЯНИЕ = {"сценарий": "S0", "режим": "оценка"}

@app.context_processor
def obshie():
    return {"список": db.query("SELECT code, name FROM scenario ORDER BY id"),
            "роль": auth.роль(), "логин": session.get("логин"),
            "можно": auth.можно}

@app.route("/vhod", methods=["GET", "POST"])
def vhod():
    ошибка = None
    if request.method == "POST":
        if request.form.get("действ") == "регистрация":
            ошибка = auth.зарегистрировать(request.form["логин"], request.form["пароль"])
        elif not auth.входит(request.form["логин"], request.form["пароль"]):
            ошибка = "Неверный логин или пароль"
        if not ошибка:
            return redirect(request.form.get("nazad") or url_for("centr"))
    return render_template("vhod.html", ошибка=ошибка, состояние=СОСТОЯНИЕ)

@app.route("/vyhod", methods=["POST"])
def vyhod():
    session.clear()
    return redirect(url_for("centr"))

def посчитать(code):
    процесс = bridge.собрать_процесс()
    сценарий = bridge.собрать_сценарий(code)

    if СОСТОЯНИЕ["режим"] == "прогон":
        настройки = {}
        if СОСТОЯНИЕ.get("доработка"):
            настройки = {"rework_stage_id": "У2", "max_reworks": 1,
                         "reject_probability": 0.1}
        результат = calc.прогон(процесс, сценарий, config.SEED, настройки)
        м = результат["metrics"]
        журнал, диаграмма = результат["events"], результат["chart"]
    else:
        м = calc.аналитика(процесс, сценарий)
        журнал, диаграмма = [], []

    данные = {
        "выпуск":         м["output_per_hour"],
        "впп":            м["lead_time_min"],
        "запасы":         м["wip_pieces"],
        "план":           м["plan_per_shift"],
        "факт":           м["shift_output"],
        "отклонение":     м["shift_deviation"],
        "цикл":           м["batch_cycle_min"],
        "себестоимость":  м["cost_rub_pc"],
        "маржа":          м["margin_rub_pc"],
        "эффект":         м["effect_rub_month"],
        "окупаемость":    м.get("payback_month"),
        "рентабельность": м.get("roi_pct"),
        "брак":           м.get("rejected_pieces", 0),
        "доработано":     м.get("reworked_pieces", 0),
        "метод":          м.get("method", СОСТОЯНИЕ["режим"]),
        "узкие":          м.get("bottleneck_resource_ids", []),
        "ресурсы":        м["resources"],
        "журнал": журнал, "диаграмма": диаграмма,
    }
    return {"процесс": процесс, "сценарий": сценарий, "д": данные}

@app.route("/")
def index():
    return redirect(url_for("centr"))

@app.route("/centr")
def centr():
    набор = посчитать(СОСТОЯНИЕ["сценарий"])
    меры = podbor.предложить(набор["процесс"], набор["сценарий"]) if auth.можно("меры") else []
    return render_template("centr.html", д=набор["д"], данные=набор,
                           состояние=СОСТОЯНИЕ, меры=меры)

@app.route("/karta")
def karta():
    return render_template("karta.html", данные=посчитать(СОСТОЯНИЕ["сценарий"]),
                           состояние=СОСТОЯНИЕ)

@app.route("/sravnenie")
def sravnenie():
    было = посчитать("S0")["д"]
    стало = посчитать("S1")["д"]
    хуже_рост = {"впп", "запасы", "цикл", "себестоимость"}
    stroki = []
    for k in ["выпуск", "впп", "запасы", "факт", "отклонение", "цикл", "себестоимость"]:
        b, s = было[k], стало[k]
        if b is None or s is None:
            continue
        d = s - b
        лучше = (d < 0) if k in хуже_рост else (d > 0)
        stroki.append({"naz": k, "bylo": b, "stalo": s,
                       "lushe": лучше and abs(d) > 1e-9,
                       "huzhe": (not лучше) and abs(d) > 1e-9})
    return render_template("sravnenie.html", stroki=stroki, состояние=СОСТОЯНИЕ)

@app.route("/perehod", methods=["POST"])
@auth.требует("сценарии")
def perehod():
    СОСТОЯНИЕ["сценарий"] = "S1" if СОСТОЯНИЕ["сценарий"] == "S0" else "S0"
    return redirect(request.form.get("nazad") or url_for("centr"))

@app.route("/rezhim", methods=["POST"])
@auth.требует("прогон")
def rezhim():
    СОСТОЯНИЕ["режим"] = "прогон" if СОСТОЯНИЕ["режим"] == "оценка" else "оценка"
    return redirect(request.form.get("nazad") or url_for("centr"))

@app.route("/proverka")
def proverka():
    процесс = bridge.собрать_процесс()
    этапы = процесс["stages"]
    ресурсы = процесс["resources"]

    def с_партией(b):
        p = dict(процесс)
        p["parameters"] = dict(процесс["parameters"], batch_size=b)
        return calc.аналитика(p, {"changes": {"batch_size": b}, "investment_rub": 0})

    r2 = с_партией(config.BATCH_SIZE_DEFAULT)
    r1 = с_партией(1)
    ключи = [("output_per_hour", "Выпуск, шт/ч"), ("lead_time_min", "Время протекания, мин"),
             ("batch_cycle_min", "Цикл партии, мин"), ("wip_pieces", "Запасы, шт"),
             ("shift_output", "Факт смены, шт"), ("cost_rub_pc", "Себестоимость, Руб/шт")]
    stroki = [{"naz": название, "a": r2[k], "b": r1[k], "d": r1[k] - r2[k]}
              for k, название in ключи]
    return render_template("proverka.html", stroki=stroki, 
                           tekushiy=config.BATCH_SIZE_DEFAULT, состояние=СОСТОЯНИЕ)

@app.route("/razbor")
def razbor():
    return render_template("razbor.html", а=analiz, и=analiz.итоги(), состояние=СОСТОЯНИЕ)

@app.context_processor
def obshie():
    return {"список": db.query("SELECT code, name FROM scenario ORDER BY id")}

@app.route("/vybor", methods=["POST"])
@auth.требует("сценарии")
def vybor():
    код = request.form.get("scenariy")
    if db.query("SELECT id FROM scenario WHERE code = ?", (код,)):
        СОСТОЯНИЕ["сценарий"] = код
    return redirect(request.form.get("nazad") or url_for("centr"))

@app.route("/dorabotka", methods=["POST"])
@auth.требует("прогон")
def dorabotka():
    СОСТОЯНИЕ["доработка"] = not СОСТОЯНИЕ.get("доработка")
    return redirect(request.form.get("nazad") or url_for("centr"))

@app.route("/primenit", methods=["POST"])
@auth.требует("сценарии")
def primenit():
    ключ = request.form["klyuch"]; зн = float(request.form["znachenie"])
    код = "М%d" % (len(db.query("SELECT id FROM scenario")) + 1)
    db.execute("INSERT INTO scenario (process_id, code, name, status, investment_rub, description) "
               "VALUES (1, ?, ?, 'рассчитан', 0, 'Мера из подбора')", (код, ключ))
    sid = db.query("SELECT id FROM scenario WHERE code = ?", (код,))[0]["id"]
    if ключ.startswith("норматив_"):
        st = db.query("SELECT id FROM stage WHERE code = ?", (ключ[9:],))[0]["id"]
        db.execute("INSERT INTO scenario_param (scenario_id, stage_id, param_key, value_num, unit) "
                   "VALUES (?, ?, 'норматив', ?, 'мин')", (sid, st, зн))
    elif ключ.startswith("количество_"):
        rs = db.query("SELECT id FROM resource WHERE code = ?", (ключ[11:],))[0]["id"]
        db.execute("INSERT INTO scenario_param (scenario_id, resource_id, param_key, value_num, unit) "
                   "VALUES (?, ?, 'количество', ?, 'ед.')", (sid, rs, int(зн)))
    else:
        db.execute("INSERT INTO scenario_param (scenario_id, param_key, value_num, unit) "
                   "VALUES (?, 'размер_партии', ?, 'шт')", (sid, int(зн)))
    СОСТОЯНИЕ["сценарий"] = код
    return redirect(request.form.get("nazad") or url_for("centr"))

@app.route("/api/sostoyanie")
def api_sostoyanie():
    набор = посчитать(СОСТОЯНИЕ["сценарий"])
    п, д = набор["процесс"], набор["д"]
    кол = {r["id"]: r.get("quantity_param") for r in п["resources"]}
    парам = п["parameters"]
    def количество(код):
        ключ = кол.get(код)
        return int(парам.get(ключ, 1)) if ключ else 1
    станки = количество("СТ") if "СТ" in кол else количество("ВР")
    операторы = количество("ОП") if "ОП" in кол else количество("СБ")
    return jsonify(станки=станки, операторы=операторы,
                   узкие=д["узкие"], выпуск=д["выпуск"],
                   режим=СОСТОЯНИЕ["режим"], сценарий=СОСТОЯНИЕ["сценарий"])

if __name__ == "__main__":
    app.run(debug=True)
