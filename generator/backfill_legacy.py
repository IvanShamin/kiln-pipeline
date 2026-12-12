"""Backfill: сводки "старой системы" 2016-2023. Всё выдуманное.
Один CSV на год: legacy_kiln_daily_YYYY.csv. Строка = печь x сутки.
Скрипт разовый; seed фиксирован -> повторный запуск даст те же файлы.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np

OUT_DIR = Path("/data/landing")
random.seed(2016)
np.random.seed(2016)

KILNS = ["K1", "K2", "K3", "K4"]
FRITS = ["FR-101", "FR-117", "FR-205", "FR-262", "FR-341"]
K4_START = date(2018, 4, 1)                 # K4 построили позже
SHUTDOWNS = [                               # плановые ремонты: печь, с, по
    ("K2", date(2019, 8, 5), date(2019, 8, 18)),
    ("K1", date(2021, 7, 12), date(2021, 7, 30)),
    ("K4", date(2023, 1, 9), date(2023, 1, 20)),
]
DIRT_RATE = 0.01                            # 1% грязи


def is_shutdown(kiln, day):
    """True, если печь в этот день на плановом ремонте."""
    for k, start, end in SHUTDOWNS:
        if k == kiln and start <= day <= end:
            return True
    return False


current_frit = {k: random.choice(FRITS) for k in KILNS}   # какая фритта сейчас на печи

for year in range(2016, 2024):                  # КАЖДЫЙ год 2016..2023
    rows = []
    day = date(year, 1, 1)
    while day.year == year:                     #   КАЖДЫЙ день этого года
        for kiln in KILNS:                      #     КАЖДАЯ печь
            if kiln == "K4" and day < K4_START:
                continue                        #     K4 ещё нет -> к следующей печи

            if random.random() < 0.08:          #     ~раз в 12 дней новая кампания
                current_frit[kiln] = random.choice(FRITS)

            if is_shutdown(kiln, day):
                downtime = 1440                 #     ремонт: стоим весь день
            elif random.random() < 0.15:
                downtime = random.randint(20, 240)   # внеплановый простой
            else:
                downtime = 0

            run_hours = round((1440 - downtime) / 60, 2)
            kg_h = np.random.normal(950 + 8 * (year - 2016), 40)   # медленный рост
            temp = np.random.normal(1420, 6)
            if kiln == "K3" and year >= 2022:                        # дрейф K3
                temp += (day - date(2022, 1, 1)).days * 0.02

            row = {
                "day": day.strftime("%d.%m.%Y"),                     # старый формат!
                "kiln": kiln,
                "frit_code": current_frit[kiln],
                "run_hours": run_hours,
                "output_kg": round(kg_h * run_hours) if run_hours > 0 else 0,
                "avg_temp_c": round(float(temp), 1) if run_hours > 0 else "",
                "downtime_min": downtime,
            }

            r = random.random()                 #     грязь старой системы:
            if r < DIRT_RATE / 2:
                continue                        #       строка потерялась
            rows.append(row)
            if r > 1 - DIRT_RATE / 2:
                rows.append(row)                #       выгружена дважды
        day += timedelta(days=1)

    out = OUT_DIR / f"legacy_kiln_daily_{year}.csv"
    with out.open("w", newline="") as f:        # "w" = перезаписать файл целиком
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{out.name}: {len(rows)} rows")
