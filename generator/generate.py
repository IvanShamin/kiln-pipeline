import csv
import random
import time                                   # NEW: для sleep
from datetime import datetime, timezone       # NEW: timezone
from pathlib import Path

OUT = Path("/data/landing/kiln_readings.csv")
INTERVAL_SEC = 2                              # NEW: пауза между строками

while True:                                   # NEW: повторяй вечно
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kiln": random.choice(["K1", "K2", "K3", "K4"]),
        "temp_c": round(random.uniform(1350, 1480), 1),
        "o2_pct": round(random.uniform(2.0, 6.0), 2),
        "kg_h": round(random.uniform(800, 1200), 1),
    }

    new_file = not OUT.exists()
    with OUT.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if new_file:
            writer.writeheader()
        writer.writerow(row)

    print("wrote:", row)
    time.sleep(INTERVAL_SEC)                  # NEW: подождать
