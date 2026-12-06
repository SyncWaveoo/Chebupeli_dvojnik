from flask import Flask, render_template, request, redirect, url_for
import db, bridge, calc, config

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
def главная():
    return redirect(url_for("центр"))

@app.route("/centr")
def центр():
    return render_template("centr.html", д=посчитать(СОСТОЯНИЕ["сценарий"])["д"],
                           состояние=СОСТОЯНИЕ)

@app.route("/karta")
def карта():
    return render_template("karta.html", данные=посчитать(СОСТОЯНИЕ["сценарий"]),
                           состояние=СОСТОЯНИЕ)

@app.route("/sravnenie")
def сравненние():
    было = посчитать("S0")["д"]
    стало = посчитать("S1")["д"]
    строки = [(k, было[k], стало[k]) for k in
              ["выпуск", "впп", "запасы", "факт", "отклонение", "цикл", "себестоимость"]]
    return render_template("sravnenie.html", строки=строки, состояние=СОСТОЯНИЕ)

@app.route("/perehod", methods=["POST"])
def переход():
    СОСТОЯНИЕ["сценарий"] = "S1" if СОСТОЯНИЕ["сценарий"] == "S0" else "S0"
    return redirect(request.form.get("nazad") or url_for("центр"))

@app.route("/rezhim", methods=["POST"])
def режим():
    СОСТОЯНИЕ["режим"] = "прогон" if СОСТОЯНИЕ["режим"] == "оценка" else "оценка"
    return redirect(request.form.get("nazad") or url_for("центр"))

if __name__ == "__main__":
    app.run(debug=True)
    