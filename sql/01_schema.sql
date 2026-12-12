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
