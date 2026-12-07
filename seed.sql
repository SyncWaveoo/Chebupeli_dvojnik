INSERT OR IGNORE INTO dataset (id, code, version, is_readonly)
VALUES (1, 'shgn-s0-v1', '1.0', 1);

INSERT OR IGNORE INTO process
    (id, dataset_code, name, product_name, batch_size, shift_hours, workdays_month, price_rub_pc, blank_rub_pc)
VALUES (1, 'shgn-s0-v1', 'Механический участок', 'Втулка штангового насоса', 10, 8, 22, 500, 120);

INSERT OR IGNORE INTO resource (id, process_id, code, name, quantity, rate_rub_h)
VALUES
    (1, 1, 'СТ', 'Станок с числовым управлением', 1, 1500),
    (2, 1, 'ОП', 'Оператор', 1, 300),
    (3, 1, 'НЛ', 'Наладчик', 1, 400),
    (4, 1, 'ОТ', 'Контролер отдела контроля', 1, 300),
    (5, 1, 'КЛ', 'Кладовщик', 1, 250);

INSERT OR IGNORE INTO stage(id, process_id, code, name, stage_type, duration_min, time_basis, sequence_no)
VALUES
    (1, 1, 'У0', 'Приемка заготовок', 'приемка', 1.0, 'шт', 1),
    (2, 1, 'У1', 'Переналадка станка', 'наладка', 20.0, 'партия', 2),
    (3, 1, 'У2', 'Обработка на станке', 'обработка', 4.0, 'шт', 3),
    (4, 1, 'У3', 'Контроль размеров', 'контроль', 1.5, 'шт', 4),
    (5, 1, 'У4', 'Сдача на склад', 'сдача', 1.0, 'шт', 5);

INSERT OR IGNORE INTO stage_resource (stage_id, resource_id) 
VALUES (1, 5), (2, 1), (2, 3), (3, 1), (3, 2), (4, 4), (5, 5);

INSERT OR IGNORE INTO scenario (id, process_id, code, name, status, investment_rub, description)
VALUES
    (1, 1, 'S0', 'Текущее состояние', 'рассчитан', 0, 'Одна переналадка 20 минут на партию из 10 втулок.'),
    (2, 1, 'S1', 'Целевое: быстрая переналадка', 'рассчитан', 50000, 'Наладка сокращена с 20 до 8 минут.');

INSERT OR IGNORE INTO scenario_param (id, scenario_id, stage_id, resource_id, param_key, value_num, unit)
VALUES (1, 2, 2, NULL, 'норматив', 8.0, 'мин/партию');

INSERT OR IGNORE INTO role (id, name)
VALUES (1, 'Руководитель'), (2, 'Гость'), (3, 'Администратор');

INSERT OR IGNORE INTO scenario (id, process_id, code, name, status, investment_rub, description)
VALUES
    (3, 1, 'S2', 'Крупная партия 20 штук', 'рассчитан', 10000, 'Реже переналадка, но дольше ожидание партии.'),
    (4, 1, 'S3', 'Второй станок и оператор', 'рассчитан', 4000000, 'Капитальное расширение участка.'),
    (5, 1, 'S4', 'Ускоренный контроль', 'рассчитан', 20000, 'Контроль не был ограничением.'),
    (6, 1, 'S5', 'Два станка, один оператор', 'рассчитан', 4000000, 'Ограничение переходит на оператора.'),
    (7, 1, 'S6', 'Три станка и быстрая переналадка', 'рассчитан', 8050000, 'Ограничение переходит на кладовщика.');

INSERT OR IGNORE INTO scenario_param (id, scenario_id, stage_id, resource_id, param_key, value_num, unit)
VALUES
    (2, 3, NULL, NULL, 'размер_партии', 20, 'шт'),
    (3, 4, NULL, 1,    'количество',     2, 'ед.'),
    (4, 4, NULL, 2,    'количество',     2, 'чел.'),
    (5, 5, 4,    NULL, 'норматив',       1, 'мин/шт'),
    (6, 6, NULL, 1,    'количество',     2, 'ед.'),
    (7, 7, NULL, 1,    'количество',     3, 'ед.'),
    (8, 7, NULL, 2,    'количество',     3, 'чел.'),
    (9, 7, 2,    NULL, 'норматив',       8, 'мин/партию');