#!/bin/bash
# Обёртка для cron: задаёт окружение явно и запускает ETL один раз.

# 1) cron не знает, где docker - говорим явно
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"

# 2) cron стартует в домашней папке - переходим в папку проекта
#    (папка этого скрипта -> на уровень выше)
cd "$(dirname "$0")/.." || exit 1

# 3) лог: один файл на день (UTC); старше 14 дней - удаляем (retention)
#    -t 1 = "stdout - это терминал?" Ручной запуск -> пишем на экран,
#    cron (не терминал) -> дописываем в файл дня.
mkdir -p logs
LOG="logs/etl_$(date -u +%F).log"
if [ ! -t 1 ]; then
    exec >> "$LOG" 2>&1
fi
find logs -name 'etl_*.log' -mtime +14 -delete

# 4) запуск; -T = без терминала (у cron его нет)
docker compose run --rm -T etl
code=$?

# 5) алерт при падении, но не чаще раза в 30 минут (throttling)
#    время последнего алерта = время изменения файла-метки
STAMP="logs/.last_alert"
if [ "$code" -ne 0 ]; then
    now=$(date +%s)
    last=$(stat -f %m "$STAMP" 2>/dev/null || echo 0)
    if [ $((now - last)) -ge 1800 ]; then
        osascript -e "display notification \"ETL failed (exit $code). See $LOG\" with title \"kiln-pipeline\""
        touch "$STAMP"
        echo "[alert]    notification sent"
    fi
fi

echo "--- exit code: $code ---"
exit $code
