-- v2 генератора: добавились feeder_hz и gas_m3h
-- additive + idempotent: можно запускать сколько угодно раз
ALTER TABLE raw.kiln_readings
    ADD COLUMN IF NOT EXISTS feeder_hz text,
    ADD COLUMN IF NOT EXISTS gas_m3h   text;

ALTER TABLE staging.kiln_readings
    ADD COLUMN IF NOT EXISTS feeder_hz numeric(4,1),   -- NULL = до v2 датчика не было
    ADD COLUMN IF NOT EXISTS gas_m3h   numeric(5,1);
