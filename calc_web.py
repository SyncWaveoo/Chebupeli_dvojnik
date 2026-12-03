"""Проверка расчёта на странице проекта ШГН.

Для отдельного запуска с установленным Flask: python calc_web.py
Страница: http://127.0.0.1:5082/shgn
В существующем приложении: from calc_web import calc_web
После создания приложения: app.register_blueprint(calc_web)
POST /api/shgn/analytics принимает изменения, например {"setup_min": 8},
или запись из shgn_scenarios.json. В ответе — показатели функции аналитика().
"""

import json
from pathlib import Path

from flask import Blueprint, Flask, jsonify, render_template, request

from calc import аналитика


DATA = Path(__file__).parent / "data"
PROCESS = json.loads((DATA / "shgn_process.json").read_text(encoding="utf-8"))
SCENARIOS = json.loads((DATA / "shgn_scenarios.json").read_text(encoding="utf-8"))["scenarios"]
calc_web = Blueprint("calc_web", __name__, template_folder="templates")


@calc_web.get("/shgn")
def comparison():
    cases = {case["code"]: case for case in SCENARIOS}
    base = PROCESS["parameters"]["setup_min"]
    target = cases["S1"]["changes"]["setup_min"]
    return render_template(
        "shgn/comparison.html",
        base_minutes=base,
        target_minutes=target,
        initial=аналитика(PROCESS, cases["S0"]),
    )


@calc_web.post("/api/shgn/analytics")
def calculate():
    scenario = request.get_json(silent=True)
    if not isinstance(scenario, dict):
        return jsonify(error="Передайте параметры сценария в виде объекта JSON."), 400
    try:
        metrics = аналитика(PROCESS, scenario)
    except (ValueError, OverflowError) as error:
        return jsonify(error=str(error)), 400
    return jsonify(metrics)


if __name__ == "__main__":
    app = Flask(__name__)
    app.register_blueprint(calc_web)
    app.run(host="127.0.0.1", port=5082)
