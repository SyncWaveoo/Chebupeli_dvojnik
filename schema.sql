CREATE TABLE IF NOT EXISTS dataset (
    id INTEGER PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    version TEXT NOT NULL,
    is_readonly INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS process (
    id INTEGER PRIMARY KEY,
    dataset_code TEXT NOT NULL REFERENCES dataset(code),
    name TEXT NOT NULL,
    product_name TEXT NOT NULL,
    batch_size INTEGER NOT NULL,
    shift_hours REAL NOT NULL,
    workdays_month INTEGER NOT NULL,
    price_rub_pc REAL NOT NULL,
    blank_rub_pc REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS stage (
    id INTEGER PRIMARY KEY,
    process_id INTEGER NOT NULL REFERENCES process(id),
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    stage_type TEXT NOT NULL,
    duration_min REAL NOT NULL,
    time_basis TEXT NOT NULL,
    sequence_no INTEGER NOT NULL,
    buffer_capacity INTEGER,
    UNIQUE (process_id, code)
);

CREATE TABLE IF NOT EXISTS resource (
    id INTEGER PRIMARY KEY,
    process_id INTEGER NOT NULL REFERENCES process(id),
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    rate_rub_h REAL NOT NULL,
    UNIQUE (process_id, code)
);

CREATE TABLE IF NOT EXISTS stage_resource (
    stage_id INTEGER NOT NULL REFERENCES stage(id),
    resource_id INTEGER NOT NULL REFERENCES resource(id),
    PRIMARY KEY (stage_id, resource_id)
);

CREATE TABLE IF NOT EXISTS scenario (
    id INTEGER PRIMARY KEY,
    process_id INTEGER NOT NULL REFERENCES process(id),
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'черновик',
    investment_rub REAL NOT NULL DEFAULT 0,
    description TEXT,
    UNIQUE (process_id, code)
);

CREATE TABLE IF NOT EXISTS scenario_param (
    id INTEGER PRIMARY KEY,
    scenario_id INTEGER NOT NULL REFERENCES scenario(id),
    stage_id INTEGER NOT NULL REFERENCES stage(id),
    process_id INTEGER NOT NULL REFERENCES process(id),
    param_key TEXT NOT NULL,
    value_num REAL NOT NULL,
    unit TEXT NOT NULL   
);

CREATE TABLE IF NOT EXISTS role (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS app_user (
    id INTEGER PRIMARY KEY,
    role_id INTEGER NOT NULL REFERENCES role(id),
    login TEXT UNIQUE NOT NULL,
    pass_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS run (
    id INTEGER PRIMARY KEY,
    scenario_id INTEGER NOT NULL REFERENCES scenario(id),
    started_by INTEGER REFERENCES app_user(id),
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    mode TEXT NOT NULL,
    input_snapshot TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS run_metric (
    id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES run(id),
    metric_code TEXT NOT NULL,
    value_num REAL,
    unit TEXT NOT NULL,
    stage_id INTEGER REFERENCES stage(id),
    resource_id INTEGER REFERENCES resource(id)
);

CREATE TABLE IF NOT EXISTS batch (
    id INTEGER PRIMARY KEY,
    process_id INTEGER NOT NULL REFERENCES process(id),
    status TEXT NOT NULL,
    current_stage_id INTEGER REFERENCES stage(id)
);

CREATE TABLE IF NOT EXISTS poi (
    id INTEGER PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    scene_key TEXT NOT NULL,
    position_xyz TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS media (
    id INTEGER PRIMARY KEY,
    poi_id INTEGER NOT NULL REFERENCES poi(id),
    type TEXT NOT NULL,
    url TEXT NOT NULL,
    caption TEXT
);

CREATE TABLE IF NOT EXISTS poi_stage (
    poi_id INTEGER NOT NULL REFERENCES poi(id),
    stage_id INTEGER NOT NULL REFERENCES stage(id),
    PRIMARY KEY (poi_id, stage_id)
);

CREATE TABLE IF NOT EXISTS tour_case (
    id INTEGER PRIMARY KEY,
    poi_id INTEGER NOT NULL REFERENCES poi(id),
    scenario_id INTEGER NOT NULL REFERENCES scenario(id),
    title TEXT NOT NULL,
    description TEXT
);

