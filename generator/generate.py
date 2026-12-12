import csv
import random
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np                            # NEW: внешняя библиотека

OUT = Path("/data/landing/kiln_readings.csv")
INTERVAL_SEC = 5

while True:
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kiln": random.choice(["K1", "K2", "K3", "K4"]),
        # NEW: около 1420, обычно +-20 (нормальное распределение)
        "temp_c": round(float(np.random.normal(1420, 20)), 1),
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
    time.sleep(INTERVAL_SEC)
