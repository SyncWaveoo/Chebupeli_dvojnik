from flask import Flask, render_template, request, redirect, url_for
import db, bridge, calc, config
import analiz

app = Flask(__name__)
db.init_db()

СОСТОЯНИЕ = {"сценарий": "S0", "режим": "оценка"}

def посчитать(code):
    процесс = bridge.собрать_процесс()
    сценарий = bridge.собрать_сценарий(code)
    база = calc.аналитика(процесс, bridge.собрать_сценарий("S0"))

    if СОСТОЯНИЕ["режим"] == "прогон":
        результат = calc.прогон(процесс, сценарий, config.SEED)
        м = результат["metrics"]
        экон = bridge.экономика_прогона(процесс, м, база)
        данные = {
            "выпуск": м["output_per_hour"],
            "впп": м["lead_time_min"],
            "запасы": м["wip_pieces"],
            "план": м["plan_pieces"],
            "факт": м["completed_pieces"],
            "отклонение": м["deviation_pieces"],
            "цикл": м["batch_cycle_min"],
            "брак": м["rejected_pieces"],
            "себестоимость": экон["себестоимость"],
            "маржа": экон["маржа"],
            "эффект": экон["эффект"],
            "ресурсы": м["resources"],
            "журнал": результат["events"],
            "диаграмма": результат["chart"],
        }
    else:
        r = calc.аналитика(процесс, сценарий)
        данные = {
            "выпуск": r["output_per_hour"],
            "впп": r["lead_time_min"],
            "запасы": r["wip_pieces"],
            "план": r["plan_per_shift"],
            "факт": r["shift_output"],
            "отклонение": r["shift_deviation"],
            "цикл": r["batch_cycle_min"],
            "брак": 0,
            "себестоимость": r["cost_rub_pc"],
            "маржа": r["margin_rub_pc"],
            "эффект": r["effect_rub_month"],
            "ресурсы": r["resources"],
            "журнал": [], "диаграмма": [],
        }
    данные["узкие"] = [rid for rid, ст in данные["ресурсы"].items()
                       if ст.get("load_pct") and ст["load_pct"] >= 99.9]
    return {"процесс": процесс, "сценарий": сценарий, "д": данные}

@app.route("/")
def index():
    return redirect(url_for("centr"))

@app.route("/centr")
def centr():
    return render_template("centr.html", д=посчитать(СОСТОЯНИЕ["сценарий"])["д"],
                           состояние=СОСТОЯНИЕ)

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
def perehod():
    СОСТОЯНИЕ["сценарий"] = "S1" if СОСТОЯНИЕ["сценарий"] == "S0" else "S0"
    return redirect(request.form.get("nazad") or url_for("centr"))

@app.route("/rezhim", methods=["POST"])
def rezhim():
    СОСТОЯНИЕ["режим"] = "прогон" if СОСТОЯНИЕ["режим"] == "оценка" else "оценка"
    return redirect(request.form.get("nazad") or url_for("centr"))

@app.route("/proverka")
def proverka():
    процесс = bridge.собрать_процесс()
    база = calc.аналитика(процесс, bridge.собрать_процесс("S0"))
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
if __name__ == "__main__":
    app.run(debug=True)
