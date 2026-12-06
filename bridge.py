"""Мост: таблицы базы данных в формат расчётного модуля"""
import db
import config

БАЗА_ВРЕМЕНИ = {"шт": "per_piece", "партия": "per_batch"}

def собрать_процесс(process_id=1):
    p = db.query("SELECT * FROM process WHERE id = ?", (process_id,))[0]
    ресурсы = db.query("SELECT * FROM resource WHERE process_id = ? ORDER BY id", (process_id,))
    этапы = db.query("SELECT * FROM stage WHERE process_id = ? ORDER BY sequence_no", (process_id,))

    parameters = {
        "batch_size": p["batch_size"],
        "shift_hours": p["shift_hours"],
        "workdays_month": p["workdays_month"],
        "price_rub_pc": p["price_rub_pc"],
        "blank_rub_pc": p["blank_rub_pc"],
        "plan_per_shift": config.PLAN_DEFAULT,
        "roi_horizon_months": config.ROI_HORIZON_MONTHS,
        "demand_per_hour": None,
    }
    resources = []
    for r in ресурсы:
        ключ = "количество_" + r["code"]
        parameters[ключ] = r["quantity"]
        resources.append({
            "id": r["code"],
            "name": r["name"],
            "quantity_param": ключ,
            "rate_rub_per_hour": r["rate_rub_h"],
        })

    stages = []
    for s in этапы:
        ключ = "норматив_" + s["code"]
        parameters[ключ] = s["duration_min"]
        связи = db.query(
            "SELECT r.code FROM stage_resource sr "
            "JOIN resource r ON r.id = sr.resource_id "
            "WHERE sr.stage_id = ? ORDER BY r.id", (s["id"],)
        )
        stages.append({
            "id": s["code"],
            "name": s["name"],
            "stage_type": s["stage_type"],
            "duration_min_param": ключ,
            "time_basis": БАЗА_ВРЕМЕНИ[s["time_basis"]],
            "resource_ids": [c["code"] for c in связи],
            "buffer_capacity": s["buffer_capacity"],
        })
    наладки = [s["id"] for s in stages if s["stage_type"] == "наладка"]
    контроли = [s["id"] for s in stages if s["stage_type"] == "контроль"]
    return {
        "dataset": p["dataset_code"],
        "name": p["name"],
        "parameters": parameters,
        "resources": resources,
        "stages": stages,
        "batch_cycle": {
            "start_stage_id": наладки[0] if наладки else stages[0]["id"],
            "end_stage_id": контроли[-1] if контроли else stages[-1]["id"],
        },
    }

def собрать_сценарий(code, process_id=1):
    s = db.query("SELECT * FROM scenario WHERE process_id = ? AND code = ?", (process_id, code))[0]
    правки = db.query("SELECT * FROM scenario_param WHERE scenario_id = ?", (s["id"],))
    этапы = {r["id"]: r["code"] for r in db.query("SELECT id, code FROM stage WHERE process_id = ?", (process_id,))}
    ресурсы = {r["id"]: r["code"] for r in db.query("SELECT id, code FROM resource WHERE process_id = ?", (process_id,))}

    changes = {}
    for p in правки:
        if p["stage_id"]:
            changes["норматив_" + этапы[p["stage_id"]]] = p["value_num"]
        elif p["resource_id"]:
            changes["количество_" + ресурсы[p["resource_id"]]] = int(p["value_num"])
        else:
            changes["batch_size"] = int(p["value_num"])
    return {
        "code": s["code"], "name": s["name"],
        "changes": changes, "investment_rub": s["investment_rub"]
        }

def экономика_прогона(процесс, метрики, базовый):
    good = метрики["completed_pieces"]
    if not good:
        return {"себестоимость": None, "маржа": None, "эффект": None}
    ставки = {r["id"]: r["rate_rub_per_hour"] for r in процесс["resources"]}
    затраты = sum(ставки[rid] * ст["busy_min"] / 60 for rid, ст in метрики["resources"].items())
    себест = процесс["parameters"]["blank_rub_pc"] + затраты / good
    цена = процесс["parameters"]["price_rub_pc"]
    фонд = процесс["parameters"]["shift_hours"] * процесс["parameters"]["workdays_month"]
    эффект = (метрики["output_per_hour"] - базовый["output_per_hour"]) * базовый["margin_rub_pc"] * фонд
    return {"себестоимость": себест, "маржа": цена - себест, "эффект": эффект}
