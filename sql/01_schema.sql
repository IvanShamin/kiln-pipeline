-- три слоя
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS mart;

-- raw: всё как пришло из CSV, текстом
CREATE TABLE IF NOT EXISTS raw.kiln_readings (
    source_file text        NOT NULL,   -- из какого файла
    row_num     integer     NOT NULL,   -- какая строка в файле
    ts          text,
    kiln        text,
    temp_c      text,
    o2_pct      text,
    kg_h        text,
    loaded_at   timestamptz NOT NULL DEFAULT now(),  -- когда загрузили
    PRIMARY KEY (source_file, row_num)  -- "адрес" строки = защита от повторной загрузки
);

-- staging: типизировано, только годные строки, одна строка на (ts, kiln)
CREATE TABLE IF NOT EXISTS staging.kiln_readings (
    ts          timestamptz  NOT NULL,
    kiln        text         NOT NULL,
    temp_c      numeric(6,1) NOT NULL,
    o2_pct      numeric(5,2) NOT NULL,
    kg_h        numeric(7,1) NOT NULL,
    source_file text         NOT NULL,   -- откуда пришла (для отладки)
    row_num     integer      NOT NULL,
    PRIMARY KEY (ts, kiln)               -- "дубль в данных" = тот же момент, та же печь
);

-- rejects: что отбросили и почему
CREATE TABLE IF NOT EXISTS staging.rejects (
    source_file text        NOT NULL,
    row_num     integer     NOT NULL,
    reason      text        NOT NULL,
    rejected_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_file, row_num)   -- одну строку не отбрасываем дважды
);

-- mart: почасовые агрегаты по печам для дашборда
CREATE TABLE IF NOT EXISTS mart.kiln_hourly (
    hour        timestamptz  NOT NULL,   -- начало часа, UTC
    kiln        text         NOT NULL,
    readings    integer      NOT NULL,   -- сколько годных показаний за час
    avg_temp_c  numeric(6,1) NOT NULL,
    min_temp_c  numeric(6,1) NOT NULL,
    max_temp_c  numeric(6,1) NOT NULL,
    avg_kg_h    numeric(7,1) NOT NULL,
    updated_at  timestamptz  NOT NULL,   -- когда строка пересчитана
    PRIMARY KEY (hour, kiln)
);

-- raw: сводки старой системы, как пришли
CREATE TABLE IF NOT EXISTS raw.legacy_kiln_daily (
    source_file  text        NOT NULL,
    row_num      integer     NOT NULL,
    day          text,
    kiln         text,
    frit_code    text,
    run_hours    text,
    output_kg    text,
    avg_temp_c   text,
    downtime_min text,
    loaded_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_file, row_num)
);

-- staging: сводки старой системы, типизировано
CREATE TABLE IF NOT EXISTS staging.legacy_kiln_daily (
    day          date         NOT NULL,
    kiln         text         NOT NULL,
    frit_code    text         NOT NULL,
    run_hours    numeric(5,2) NOT NULL,
    output_kg    integer      NOT NULL,
    avg_temp_c   numeric(6,1),            -- NULL = печь не работала (это не брак)
    downtime_min integer      NOT NULL,
    source_file  text         NOT NULL,
    row_num      integer      NOT NULL,
    PRIMARY KEY (day, kiln)
);
