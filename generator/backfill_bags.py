"""Backfill "новой системы": big bags + лаборатория, 2024-01-01 .. вчера.
Всё выдуманное. Файлы по месяцам: bags_YYYY-MM.csv и lab_YYYY-MM.csv
"""
import csv
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

OUT_DIR = Path("/data/landing")
random.seed(2024)
np.random.seed(2024)

KILNS = ["K1", "K2", "K3", "K4"]
FRITS = ["FR-101", "FR-117", "FR-205", "FR-262", "FR-341"]
START = date(2024, 1, 1)
END = datetime.now(timezone.utc).date() - timedelta(days=1)    # по вчера включительно
SHUTDOWNS = [
    ("K2", date(2024, 9, 2), date(2024, 9, 15)),
    ("K1", date(2025, 2, 10), date(2025, 2, 23)),
    ("K4", date(2026, 6, 1), date(2026, 6, 12)),
]
K3_FIX = date(2025, 3, 1)      # замена термопары на K3: дрейф заканчивается


def is_shutdown(kiln, day):
    for k, start, end in SHUTDOWNS:
        if k == kiln and start <= day <= end:
            return True
    return False


def in_spec(moisture, d50, color_de, visc):
    """Выдуманные нормы лаборатории."""
    return moisture <= 0.5 and 9 <= d50 <= 15 and color_de <= 1.5 and 35 <= visc <= 55


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


current_frit = {k: random.choice(FRITS) for k in KILNS}
seq_by_year = {}                 # сквозной номер мешка внутри года
bags_by_month = {}               # "2024-03" -> список мешков
lab_by_month = {}                # "2024-03" -> список проб

day = START
while day <= END:                                    # КАЖДЫЙ день
    for kiln in KILNS:                               #   КАЖДАЯ печь
        if is_shutdown(kiln, day):
            continue
        if random.random() < 0.08:
            current_frit[kiln] = random.choice(FRITS)

        kg_h = float(np.random.normal(1000, 40))
        # дрейф K3: перегрев растёт со временем, пока не заменили термопару
        overheat = 0.0
        if kiln == "K3" and day < K3_FIX:
            overheat = (day - date(2022, 1, 1)).days * 0.02

        t = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        day_end = t + timedelta(days=1)
        while True:                                  #     мешок за мешком
            weight = round(float(np.random.normal(1000, 8)), 1)
            t = t + timedelta(hours=weight / kg_h)   #     время наполнения
            if t >= day_end:
                break                                #     сутки кончились

            seq_by_year[t.year] = seq_by_year.get(t.year, 0) + 1
            bag_id = f"BB-{t:%y}-{seq_by_year[t.year]:06d}"
            month = t.strftime("%Y-%m")

            bags_by_month.setdefault(month, []).append({
                "bag_id": bag_id,
                "kiln": kiln,
                "frit_code": current_frit[kiln],
                "filled_at": t.isoformat(timespec="seconds"),
                "weight_kg": weight,
            })

            # лабораторная проба этого мешка
            moisture = round(abs(float(np.random.normal(0.30, 0.07))), 2)
            d50 = round(float(np.random.normal(12, 1.2)), 1)
            color_de = round(abs(float(np.random.normal(0.6 + overheat * 0.03, 0.3))), 2)
            visc = round(float(np.random.normal(45, 3.5)), 1)
            result = "PASS" if in_spec(moisture, d50, color_de, visc) else "FAIL"

            sample = {
                "bag_id": bag_id,
                "sampled_at": (t + timedelta(minutes=random.randint(30, 120))).isoformat(timespec="seconds"),
                "moisture_pct": moisture,
                "d50_um": d50,
                "color_de": color_de,
                "viscosity_s": visc,
                "result": result,
            }

            # грязь новой системы
            r = random.random()
            if r < 0.01:
                continue                                       # пробу не сделали
            if r < 0.012:
                sample["bag_id"] = bag_id[:-1] + "X"           # опечатка в bag_id
            if r > 0.997:
                sample["result"] = "PASS" if result == "FAIL" else "FAIL"   # итог не сходится с цифрами
            lab_by_month.setdefault(month, []).append(sample)
            if 0.993 < r <= 0.997:
                lab_by_month[month].append(dict(sample))        # дубль пробы
    day += timedelta(days=1)

for month, rows in sorted(bags_by_month.items()):
    write_csv(OUT_DIR / f"bags_{month}.csv", rows)
for month, rows in sorted(lab_by_month.items()):
    write_csv(OUT_DIR / f"lab_{month}.csv", rows)

total_bags = sum(len(v) for v in bags_by_month.values())
total_lab = sum(len(v) for v in lab_by_month.values())
print(f"{len(bags_by_month)} months: bags={total_bags} lab_samples={total_lab}")
