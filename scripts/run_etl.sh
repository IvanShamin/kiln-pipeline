#!/bin/bash
# Обёртка для cron: задаёт окружение явно и запускает ETL один раз.

# 1) cron не знает, где docker - говорим явно
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"

# 2) cron стартует в домашней папке - переходим в папку проекта
#    (папка этого скрипта -> на уровень выше)
cd "$(dirname "$0")/.." || exit 1

# 3) запуск; -T = без терминала (у cron его нет)
docker compose run --rm -T etl
code=$?

echo "--- exit code: $code ---"
exit $code
