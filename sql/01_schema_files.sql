-- журнал файлов landing: что уже видели и загрузили
CREATE TABLE IF NOT EXISTS raw.file_log (
    source_file text        PRIMARY KEY,
    size_bytes  bigint      NOT NULL,   -- размер файла при последней загрузке
    rows_loaded integer     NOT NULL,   -- сколько строк в нём было
    updated_at  timestamptz NOT NULL DEFAULT now()
);
