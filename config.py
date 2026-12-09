import os
from pathlib import Path

#Настройки прототипа. Место для значений по умолчанию
DB_PATH = "twin.db" #файл базы данных
SCHEMA_PATH = "schema.sql" #описание таблиц
SEED_PATH = "seed.sql" #начальные данные
SEED = 17 #зерно генератора: одно и то же зерно - один и тот же результат

BATCH_SIZE_DEFAULT = 2 #размер партии по умолчанию

PLAN_DEFAULT = 80 #план смены, в шт
TOL_OUTPUT = 0.05 #допуск сверки выпуска, в шт/ч
TOL_TIME = 0.10 # допуск сверки времени, в мин
TOL_COST = 0.50 # допуск сверки себестоимости, в рублях
 
ROI_HORIZON_MONTHS = 36 #горизонт расчёта рентабельности

# Ключ подписи сессии: создаётся один раз и сохраняется в файл.
# Без этого при каждом перезапуске пользователя выкидывало бы из входа.
_KEY_FILE = Path(__file__).parent / ".secret"
if _KEY_FILE.exists():
    SECRET_KEY = _KEY_FILE.read_bytes()
else:
    SECRET_KEY = os.urandom(24)
    _KEY_FILE.write_bytes(SECRET_KEY)