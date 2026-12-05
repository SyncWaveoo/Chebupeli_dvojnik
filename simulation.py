"""Событийная имитация линейного маршрута. Единица времени — минута."""

from __future__ import annotations

import heapq
import math
import random
from collections import defaultdict, deque
from dataclasses import dataclass, field
from itertools import count


@dataclass(eq=False, slots=True)
class Unit:
    resource: str
    number: int
    state: str = "starved"
    since: float = 0
    job: Job | None = None
    reservation: tuple | None = None
    down: int = 0
    totals: dict = field(default_factory=lambda: defaultdict(float))


@dataclass(eq=False, slots=True)
class Job:
    stage: int
    piece: int
    units: list[Unit] | tuple[Unit, ...]
    remaining: float
    due: float | None = None
    done: bool = False
    version: int = 0


def _value(value, name, low=0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < low:
        raise ValueError(f"Недопустимое значение {name}")
    return value


class FlowSimulation:
    def __init__(self, process, params, capacity, seed, settings):
        if type(seed) is not int:
            raise ValueError("Зерно генератора должно быть целым числом")
        known = {"duration_min", "warmup_min", "spread", "reject_probability", "inspection_stage_id",
                 "arrival_per_hour", "trace", "buffers", "failures"}
        if settings.keys() - known:
            raise ValueError("Неизвестные настройки прогона: " + ", ".join(sorted(settings.keys() - known)))
        self.rng = random.Random(seed)
        self.seed = seed
        self.batch = int(params["batch_size"])
        self.stages = process["stages"]
        self.ids = [s["id"] for s in self.stages]
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("Коды этапов должны быть уникальными")
        n = len(self.stages)
        self.units = {
            r["id"]: [Unit(r["id"], i + 1) for i in range(int(params[r["quantity_param"]]))]
            for r in process["resources"]
        }
        self.required = [s["resource_ids"] for s in self.stages]
        # Один возможный комплект не требует повторного подбора экземпляров.
        self.fixed_units = [
            tuple(self.units[r][0] for r in ids) if all(len(self.units[r]) == 1 for r in ids) else None
            for ids in self.required
        ]
        self.fixed_labels = [dict.fromkeys(ids, 1) for ids in self.required]
        self.all_units = [unit for pool in self.units.values() for unit in pool]
        self.reverse_order = tuple(reversed(range(n)))
        self.duration = [params[s["duration_min_param"]] for s in self.stages]
        self.is_setup = [s["time_basis"] == "per_batch" for s in self.stages]
        # Общая оснастка наладки и следующей операции закрепляется за партией.
        self.shared = [
            set(self.required[i]).intersection(self.required[i+1])
            if self.is_setup[i] and i+1 < n and not self.is_setup[i+1] else set()
            for i in range(n)
        ]
        self.prepared = [dict() for _ in self.stages]
        self.reserved = {}
        self.processed = defaultdict(int)
        bounds = process.get("batch_cycle", {})
        self.first = self.ids.index(bounds.get("start_stage_id", self.ids[0]))
        self.last = self.ids.index(bounds.get("end_stage_id", self.ids[-1]))
        self.inspect = self.ids.index(settings.get("inspection_stage_id", self.ids[self.last]))
        self.window = _value(settings.get("duration_min", params.get("shift_hours", 8)*60), "duration_min")
        if not self.window:
            raise ValueError("Интервал измерения должен быть положительным")
        self.start = _value(settings.get("warmup_min", self.window), "warmup_min")
        self.stop = self.start + self.window
        self.spread = _value(settings.get("spread", 0), "spread")
        self.scrap = _value(settings.get("reject_probability", 0), "reject_probability")
        if self.spread > 1 or self.scrap > 1:
            raise ValueError("Разброс и вероятность брака задаются от 0 до 1")
        if self.scrap and (self.inspect < self.last or any(self.is_setup[self.inspect:])):
            raise ValueError("Отбраковка поддерживается на конечном контроле или позднее")
        demand = params.get("demand_per_hour")
        default_rate = capacity if demand is None else demand
        self.rate = _value(settings.get("arrival_per_hour", default_rate), "arrival_per_hour")
        self.plan = params.get("plan_per_shift")
        if self.plan is not None:
            if params.get("shift_hours", 8) <= 0:
                raise ValueError("Для сменного плана длительность смены должна быть положительной")
            self.plan = self.plan * self.window / (params.get("shift_hours", 8)*60)
        self.trace = settings.get("trace", True)
        self.log, self.chart = [], []
        buffers = settings.get("buffers", {})
        if set(buffers) - set(self.ids[1:]):
            raise ValueError("Буфер задаётся кодом этапа, перед которым он находится, кроме входа")
        self.limits = [buffers.get(s["id"], s.get("buffer_capacity")) for s in self.stages]
        if any(v is not None and (type(v) is not int or v < 0) for v in self.limits):
            raise ValueError("Ёмкость буфера должна быть целой неотрицательной или null")
        self.queues = [deque() for _ in self.stages]
        self.finished = [deque() for _ in self.stages]
        self.events = []
        self.serial = count()
        self.now = 0
        self.arrivals = {}
        self.cycle_starts, self.cycle_counts = {}, defaultdict(int)
        self.cycle_total = self.cycles = self.good = self.bad = self.wip = 0
        self.lead_total = self.area = 0.0
        if self.rate:
            self.schedule(0, "arrival", 0)
        for f in settings.get("failures", []):
            idx = f.get("unit", 1)
            pool = self.units.get(f["resource_id"], [])
            if type(idx) is not int or not 1 <= idx <= len(pool):
                raise ValueError("Неизвестный экземпляр ресурса для отказа")
            when = _value(f["at_min"], "at_min")
            repair = _value(f["duration_min"], "duration_min")
            if not repair:
                raise ValueError("Длительность ремонта должна быть положительной")
            self.schedule(when, "failure", pool[idx-1])
            self.schedule(when+repair, "repair", pool[idx-1])

    def schedule(self, when, kind, value):
        # Операцию, закончившуюся точно в момент отказа, успеваем завершить.
        heapq.heappush(self.events, (when, kind != "finish", next(self.serial), kind, value))

    def record(self, kind, **data):
        if self.trace and self.start <= self.now <= self.stop:
            data["time_min"] = self.now
            data["event"] = kind
            self.log.append(data)

    def state(self, unit, state):
        if unit.state == state:
            return
        begin = max(self.start, unit.since)
        if self.now > begin:
            unit.totals[unit.state] += self.now-begin
            if self.trace:
                self.chart.append({"resource_id": unit.resource, "unit": unit.number,
                                   "start_min": begin, "end_min": self.now, "state": unit.state})
        unit.state, unit.since = state, self.now

    def release(self, job):
        for u in job.units:
            u.job = None

    def supply(self, i):
        if self.queues[i]:
            return self.queues[i][0]
        if i and self.finished[i-1]:
            return self.finished[i-1][0].piece
        return None

    def take(self, i, offset=0):
        if self.queues[i]:
            queue = self.queues[i]
            if i and self.finished[i-1]:
                self.again = True
            if not offset:
                return queue.popleft()
            piece = queue[offset]
            del queue[offset]
            return piece
        job = self.finished[i-1].popleft()
        self.release(job)
        self.again = True
        return job.piece

    def assign(self, i, batch, handoff=None):
        fixed = self.fixed_units[i]
        if fixed is not None:
            for u in fixed:
                if u.down or (u.job is not None and u.job is not handoff):
                    return None
                if u.reservation is not None and u.reservation != (i, batch):
                    return None
            return fixed
        chosen = []
        reserved = self.reserved.get((i, batch), {})
        for rid in self.required[i]:
            candidates = (reserved[rid],) if rid in reserved else self.units[rid]
            for u in candidates:
                if not u.down and (u.job is None or u.job is handoff) and u.reservation in (None, (i,batch)):
                    chosen.append(u)
                    break
            else:
                return None
        return chosen

    def resume(self, job):
        job.due = self.now + job.remaining
        self.schedule(job.due, "finish", (job, job.version))

    def dispatch(self, i):
        piece = self.supply(i)
        if piece is None:
            return False
        batch = piece // self.batch
        if self.is_setup[i] and batch in self.prepared[i]:
            left = self.prepared[i][batch]
            if left < 1 or self.finished[i]:
                return False
            self.take(i)
            self.prepared[i][batch] -= 1
            if left == 1:
                del self.prepared[i][batch]
            if i < self.last and self.limits[i+1] is None:
                self.queues[i+1].append(piece)
            else:
                self.transfer(Job(i, piece, [], 0, done=True))
            self.again = True
            return True
        queue = self.queues[i]
        handoff = self.finished[i-1][0] if not queue and i else None
        units = self.assign(i, batch, handoff)
        offset = 0
        # У параллельных линий своя оснастка. Первая деталь очереди может
        # ждать свою линию, пока следующая партия уже может работать на другой.
        if units is None and i and self.shared[i-1] and len(self.reserved) > 1 and queue:
            seen = {batch}
            for idx, other in enumerate(queue):
                other_batch = other // self.batch
                if other_batch not in seen:
                    seen.add(other_batch)
                    units = self.assign(i, other_batch)
                    if units is not None:
                        offset, piece, batch = idx, other, other_batch
                        break
        if units is None:
            return False
        self.take(i, offset)
        minutes = self.duration[i]
        if self.spread:
            minutes = self.rng.triangular(minutes*(1-self.spread), minutes*(1+self.spread), minutes)
        job = Job(i, piece, units, minutes)
        if self.is_setup[i]:
            self.prepared[i][batch] = 0
        if self.shared[i]:
            key = (i+1, batch)
            self.reserved[key] = {u.resource:u for u in units if u.resource in self.shared[i]}
            for u in self.reserved[key].values():
                u.reservation = key
        if i == self.first:
            self.cycle_starts.setdefault(batch, self.now)
        for u in units:
            u.job = job
        if self.trace and self.now >= self.start:
            if units is self.fixed_units[i]:
                labels = self.fixed_labels[i].copy()
            else:
                labels = {u.resource: u.number for u in units}
            self.log.append({"event": "start", "time_min": self.now, "stage_id": self.ids[i],
                             "piece": piece, "batch": batch, "units": labels})
        self.resume(job)
        return True

    def exit_piece(self, piece, rejected):
        self.wip -= 1
        arrival = self.arrivals.pop(piece)
        if self.start < self.now <= self.stop:
            self.bad += int(rejected)
            self.good += int(not rejected)
            self.lead_total += self.now-arrival
        if self.trace and self.now >= self.start:
            self.log.append({"event": "reject" if rejected else "exit", "time_min": self.now,
                             "piece": piece, "batch": piece//self.batch})

    def transfer(self, job):
        i, batch = job.stage, job.piece//self.batch
        if i == self.last:
            self.cycle_counts[batch] += 1
            if self.cycle_counts[batch] == self.batch:
                elapsed = self.now-self.cycle_starts.pop(batch)
                del self.cycle_counts[batch]
                if self.start < self.now <= self.stop:
                    self.cycles += 1
                    self.cycle_total += elapsed
        rejected = i == self.inspect and self.scrap and self.rng.random() < self.scrap
        if i == len(self.stages)-1 or rejected:
            self.release(job)
            self.exit_piece(job.piece, rejected)
        else:
            limit = self.limits[i+1]
            if not self.finished[i] and (limit is None or len(self.queues[i+1]) < limit):
                self.queues[i+1].append(job.piece)
                self.release(job)
            else:
                self.finished[i].append(job)

    def finish(self, job):
        i, batch = job.stage, job.piece//self.batch
        job.done = True
        job.due = None
        if self.is_setup[i]:
            if self.batch > 1:
                self.prepared[i][batch] = self.batch-1
            else:
                del self.prepared[i][batch]
        key = (i, batch)
        if key in self.reserved:
            self.processed[key] += 1
            if self.processed[key] == self.batch:
                for u in self.reserved.pop(key).values():
                    u.reservation = None
                del self.processed[key]
        if self.trace and self.now >= self.start:
            event = "finish_setup" if self.is_setup[i] else "finish"
            if i == self.inspect:
                event = "finish_control"
            self.log.append({"event": event, "time_min": self.now, "stage_id": self.ids[i],
                             "piece": job.piece, "batch": batch})
        self.transfer(job)

    def settle(self):
        # Сначала выгружаем готовые детали. При нулевой ёмкости следующий
        # этап забирает деталь непосредственно с предыдущей операции.
        self.again = True
        while self.again:
            self.again = False
            for i in self.reverse_order:
                if i and self.finished[i-1]:
                    ready, queue, limit = self.finished[i-1], self.queues[i], self.limits[i]
                    while ready and (limit is None or len(queue) < limit):
                        job = ready.popleft()
                        queue.append(job.piece)
                        self.release(job)
                        self.again = True
                while (self.queues[i] or (i and self.finished[i-1])) and self.dispatch(i):
                    pass
        waiting = set()
        for i, queue in enumerate(self.queues):
            if queue or (i and self.finished[i-1]):
                if not self.is_setup[i] or self.supply(i)//self.batch not in self.prepared[i]:
                    waiting.update(self.required[i])
        for u in self.all_units:
            if u.down:
                state = "down"
            elif u.job is None:
                state = "waiting" if u.resource in waiting else "starved"
            elif u.job.done:
                state = "blocked"
            elif u.job.due is None:
                state = "waiting"
            else:
                state = "setup" if self.is_setup[u.job.stage] else "working"
            if state != u.state:
                self.state(u, state)

    def outage(self, u, failed):
        job = u.job
        u.down += 1 if failed else -1
        if job is not None and not job.done:
            if failed and job.due is not None:
                job.remaining = max(0, job.due-self.now)
                job.version += 1
                job.due = None
            elif not failed and job.due is None and not any(x.down for x in job.units):
                self.resume(job)
        self.record("failure" if failed else "repair", resource_id=u.resource, unit=u.number)

    def advance(self, t):
        self.area += self.wip * max(0, t-max(self.now,self.start))
        self.now = t

    def run(self):
        while self.events and self.events[0][0] <= self.stop:
            self.advance(self.events[0][0])
            while self.events and self.events[0][0] == self.now:
                _, _, _, kind, value = heapq.heappop(self.events)
                if kind == "arrival":
                    if self.now == self.stop:
                        continue
                    first = value*self.batch
                    self.queues[0].extend(range(first, first+self.batch))
                    self.arrivals.update(dict.fromkeys(range(first, first+self.batch), self.now))
                    self.wip += self.batch
                    self.record("arrival", batch=value, quantity=self.batch)
                    self.schedule((value+1)*self.batch*60/self.rate, kind, value+1)
                elif kind == "finish":
                    job, version = value
                    if version == job.version:
                        self.finish(job)
                else:
                    self.outage(value, kind == "failure")
            self.settle()
        self.advance(self.stop)
        resources = {}
        for rid, pool in self.units.items():
            totals = defaultdict(float)
            for u in pool:
                self.state(u, "end")
                for state, duration in u.totals.items():
                    totals[state] += duration
            available = max(0, self.window*len(pool)-totals["down"])
            busy = totals["working"]+totals["setup"]
            resources[rid] = dict(available_min=available, busy_min=busy,
                                  load_pct=100*busy/available if available > 0 else None,
                                  blocked_pct=100*totals["blocked"]/available if available > 0 else None,
                                  starved_pct=100*totals["starved"]/available if available > 0 else None,
                                  state_minutes=dict(totals))
        exits = self.good+self.bad
        metrics = dict(output_per_hour=self.good*60/self.window, completed_pieces=self.good,
                       rejected_pieces=self.bad, plan_pieces=self.plan,
                       deviation_pieces=self.good-self.plan if self.plan is not None else None,
                       completed_cycles=self.cycles,
                       batch_cycle_min=self.cycle_total/self.cycles if self.cycles else None,
                       lead_time_min=self.lead_total/exits if exits else None,
                       wip_pieces=self.area/self.window, resources=resources)
        return dict(metrics=metrics, events=self.log, chart=self.chart, seed=self.seed,
                    warmup_min=self.start, duration_min=self.window)
