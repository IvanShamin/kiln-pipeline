import csv
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

OUT = Path("/data/landing/kiln_readings.csv")
INTERVAL_SEC = float(os.getenv("INTERVAL_SEC", "5"))
DIRT_RATE = float(os.getenv("DIRT_RATE", "0.03"))   # NEW: доля "грязных" строк

SEED = os.getenv("SEED")                            # NEW: seed (по умолчанию нет)
if SEED is not None:                                # NEW: если задан -
    random.seed(int(SEED))                          #      фиксируем random
    np.random.seed(int(SEED))                       #      и numpy

while True:
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kiln": random.choice(["K1", "K2", "K3", "K4"]),
        "temp_c": round(float(np.random.normal(1420, 20)), 1),
        "o2_pct": round(random.uniform(2.0, 6.0), 2),
        "kg_h": round(random.uniform(800, 1200), 1),
    }

    rows_to_write = [row]                           # NEW: обычно одна строка
    if random.random() < DIRT_RATE:                 # NEW: в ~3% случаев портим
        dirt = random.choice(["missing", "zero", "duplicate"])
        if dirt == "missing":
            row["temp_c"] = ""                      #   пустое значение
        elif dirt == "zero":
            row["temp_c"] = 0.0                     #   глюк датчика
        else:
            rows_to_write = [row, row]              #   та же строка дважды
        print("DIRT:", dirt)

    new_file = not OUT.exists()
    with OUT.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if new_file:
            writer.writeheader()
        for r in rows_to_write:                     # NEW: записать каждую строку
            writer.writerow(r)

    print("wrote:", row)
    time.sleep(INTERVAL_SEC)
