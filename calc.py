"""Аналитическая оценка выпуска, времени, запасов и экономики процесса."""

from math import isclose, isfinite
from simulation import FlowSimulation


def _number(value, name):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{name}: ожидается конечное число")
    return value


def _count(value, name, minimum):
    value = _number(value, name)
    if value < minimum or value != int(value):
        raise ValueError(f"{name}: ожидается целое число от {minimum}")
    return int(value)


def _optional_amount(value, name):
    if value is not None and _number(value, name) < 0:
        raise ValueError(f"{name}: ожидается неотрицательное число")
    return value


def _batch_cycle(process, params, batch):
    """Норматив от начала заданного участка маршрута до конца последнего контроля."""
    bounds = process.get("batch_cycle")
    if bounds is None:
        return None
    stages = process["stages"]
    ids = [s["id"] for s in stages]
    start = ids.index(bounds["start_stage_id"])
    end = ids.index(bounds["end_stage_id"])
    if end < start or stages[end]["time_basis"] != "per_piece":
        raise ValueError("Цикл должен заканчиваться штучным этапом после начала цикла")
    setup = 0.0
    longest = 0.0
    for stage in stages[start:end]:
        minutes = params[stage["duration_min_param"]]
        if stage["time_basis"] == "per_batch":
            setup += minutes
        else:
            longest = max(longest, minutes)
    control = params[stages[end]["duration_min_param"]]
    # При медленном контроле интервал между деталями задаёт пост контроля.
    return setup + longest + control + (batch - 1) * max(longest, control)


def _operating_metrics(процесс, params):
    batch = _count(params["batch_size"], "batch_size", 1)
    demand = params.get("demand_per_hour")
    if demand is not None and _number(demand, "demand_per_hour") < 0:
        raise ValueError("Спрос должен быть неотрицательным")

    resources = {}
    for spec in процесс["resources"]:
        rid = spec["id"]
        if rid in resources:
            raise ValueError(f"Повторяется код ресурса: {rid}")
        quantity_param = spec["quantity_param"]
        resources[rid] = {
            "name": spec["name"],
            "quantity": _count(params[quantity_param], quantity_param, 0),
            "labor_min_per_piece": 0.0,
        }

    setup_minutes = 0.0
    piece_minutes = 0.0
    for stage in процесс["stages"]:
        duration_param = stage["duration_min_param"]
        minutes = _number(params[duration_param], duration_param)
        if minutes <= 0:
            raise ValueError(f"{duration_param}: норматив должен быть больше нуля")
        if stage["time_basis"] == "per_batch":
            setup_minutes += minutes
            minutes /= batch
        elif stage["time_basis"] == "per_piece":
            piece_minutes += minutes
        else:
            raise ValueError(f"Неизвестная база времени этапа {stage['id']}")

        required = stage["resource_ids"]
        if not required or len(required) != len(set(required)):
            raise ValueError(f"У этапа {stage['id']} пустой список или повтор ресурса")
        for rid in required:
            if rid not in resources:
                raise ValueError(f"Этап {stage['id']} ссылается на неизвестный ресурс {rid}")
            resources[rid]["labor_min_per_piece"] += minutes

    capacities = {}
    for rid, resource in resources.items():
        labor = resource["labor_min_per_piece"]
        if labor > 0:
            capacities[rid] = 60 * resource["quantity"] / labor
        resource["capacity_per_hour"] = capacities.get(rid)
    if not capacities:
        raise ValueError("Для расчёта нужен хотя бы один этап с ресурсом")

    capacity = min(capacities.values())
    output = capacity if demand is None else min(capacity, demand)
    demand_limits = demand is not None and demand < capacity
    bottlenecks = []
    for rid, resource in resources.items():
        if capacity == 0:
            resource["load_pct"] = None
        elif rid in capacities:
            resource["load_pct"] = 100 * output / capacities[rid]
        else:
            resource["load_pct"] = 0.0
        if rid in capacities and not demand_limits and isclose(capacities[rid], capacity):
            bottlenecks.append(rid)

    takt = 60 / output if output > 0 else None
    lead_time = setup_minutes + piece_minutes + (batch - 1) * takt if takt is not None else None
    shift_hours = _optional_amount(params.get("shift_hours"), "shift_hours")
    shift_output = output * shift_hours if shift_hours is not None else None
    plan = _optional_amount(params.get("plan_per_shift"), "plan_per_shift")

    cost = _optional_amount(params.get("blank_rub_pc"), "blank_rub_pc") if capacity > 0 else None
    for spec in процесс["resources"]:
        rate = _optional_amount(spec.get("rate_rub_per_hour"), "rate_rub_per_hour")
        labor = resources[spec["id"]]["labor_min_per_piece"]
        if labor and cost is not None:
            cost = cost + rate * labor / 60 if rate is not None else None
    price = _optional_amount(params.get("price_rub_pc"), "price_rub_pc")
    return {
        "output_per_hour": output,
        "capacity_per_hour": capacity,
        "bottleneck_resource_ids": bottlenecks,
        "limited_by_demand": demand_limits,
        "resources": resources,
        "takt_min": takt,
        "batch_cycle_min": _batch_cycle(процесс, params, batch) if capacity > 0 else None,
        "lead_time_min": lead_time,
        "wip_pieces": output * lead_time / 60 if lead_time is not None else None,
        "shift_output": shift_output,
        "plan_per_shift": plan,
        "shift_deviation": shift_output - plan if shift_output is not None and plan is not None else None,
        "cost_rub_pc": cost,
        "margin_rub_pc": price - cost if price is not None and cost is not None else None,
    }


def аналитика(процесс, сценарий):
    """Возвращает JSON-совместимые показатели без округления и изменения входов.

    Сценарий — запись с changes и investment_rub или словарь изменений.
    Без указанной инвестиции окупаемость изменённого сценария неизвестна.
    Времена в минутах, загрузка и ROI в процентах. shift_output — выпуск
    установившегося потока. Наблюдаемый выпуск смены даст событийный прогон.
    None означает, что показатель не определён или для него нет данных.
    """
    params, investment = _scenario(процесс, сценарий)
    result = _operating_metrics(процесс, params)
    base = процесс["parameters"]
    baseline = result if params == base else _operating_metrics(процесс, base)
    result.update(_investment_metrics(params, investment, result["output_per_hour"], baseline))
    # В нормативной оценке базовые операции выполняются без брака.
    result.update(method="analytic", rejected_pieces=0, reworked_pieces=0, scrap_final_pieces=0)
    return result


def _scenario(процесс, сценарий):
    changes = сценарий.get("changes", сценарий)
    base = процесс["parameters"]
    if not isinstance(changes, dict):
        raise ValueError("Изменения сценария должны быть словарём")
    unknown = changes.keys() - base.keys()
    if unknown:
        raise ValueError(f"Неизвестные параметры: {', '.join(sorted(unknown))}")
    params = base | changes
    investment = _optional_amount(
        сценарий.get("investment_rub", None if changes else 0), "investment_rub"
    )
    return params, investment


def _investment_metrics(params, investment, output, baseline):
    days = _optional_amount(params.get("workdays_month"), "workdays_month")
    horizon = _optional_amount(params.get("roi_horizon_months"), "roi_horizon_months")
    margin = baseline["margin_rub_pc"]
    effect = None
    if margin is not None and days is not None and params.get("shift_hours") is not None:
        gain_per_hour = output - baseline["output_per_hour"]
        effect = gain_per_hour * margin * params["shift_hours"] * days
    payback = None
    roi = None
    if effect is not None and investment is not None:
        if effect > 0:
            payback = investment / effect
        if investment > 0 and horizon is not None:
            roi = (horizon * effect - investment) / investment * 100
    return {
        "investment_rub": investment,
        "effect_rub_month": effect,
        "payback_month": payback,
        "roi_horizon_months": horizon,
        "roi_pct": roi,
    }


def _observed_cost(процесс, params, metrics):
    good = metrics["completed_pieces"]
    blank = params.get("blank_rub_pc")
    if not good or blank is None:
        return None
    labor_cost = 0.0
    for spec in процесс["resources"]:
        minutes = metrics["resources"][spec["id"]]["busy_min"]
        if minutes:
            rate = spec.get("rate_rub_per_hour")
            if rate is None:
                return None
            labor_cost += minutes * rate / 60
    return blank + labor_cost / good


def прогон(процесс, сценарий, зерно, настройки=None):
    """Моделирует поток в окне (warmup_min, warmup_min + duration_min].

    Разогрев и измерение по умолчанию длятся по одной смене; warmup_min=0
    включает запуск с пустого участка. Партии приходят равномерно, в темпе
    заданного спроса или нормативной мощности. arrival_per_hour меняет этот темп.
    buffers задаёт места перед этапом: null — без ограничения, 0 — прямая
    передача. spread задаёт относительный полуразмах треугольного распределения.
    failures — интервалы {resource_id, unit, at_min, duration_min} от начала
    запуска. reject_probability — вероятность брака на конечном контроле.
    rework_stage_id задаёт штучный этап возврата с контроля. max_reworks
    ограничивает число возвратов детали (по умолчанию один при заданном этапе).
    Без маршрута возврата деталь при браке списывается.
    trace=False отключает запись журнала и диаграммы, сохраняя измерения.
    Времена журнала абсолютны от запуска; показатели измеряются после разогрева.
    """
    params, investment = _scenario(процесс, сценарий)
    reference = _operating_metrics(процесс, params)
    flow = FlowSimulation(процесс, params, reference["capacity_per_hour"], зерно, настройки or {})
    result = flow.run()
    m = result["metrics"]
    cost = _observed_cost(процесс, params, m)
    price = params.get("price_rub_pc")
    base = процесс["parameters"]
    baseline = reference if params == base else _operating_metrics(процесс, base)
    m.update(_investment_metrics(params, investment, m["output_per_hour"], baseline))
    m.update(method="simulation", cost_rub_pc=cost,
             margin_rub_pc=price-cost if price is not None and cost is not None else None,
             shift_output=m["completed_pieces"], shift_deviation=m["deviation_pieces"],
             plan_per_shift=m["plan_pieces"])
    return result
