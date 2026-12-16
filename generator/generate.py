import csv
import os
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ===== настройки из окружения =====
OUT_DIR = Path(os.getenv("OUT_DIR", "/data/landing"))
INTERVAL_SEC = float(os.getenv("INTERVAL_SEC", "10"))
DIRT_RATE = float(os.getenv("DIRT_RATE", "0.01"))
# буфер контроллера: что не успели отправить, пока система лежала, досылаем потом
BUFFER_MAX_H = float(os.getenv("BUFFER_MAX_H", "24"))   # ёмкость буфера, часов
DRAIN_PER_TICK = int(os.getenv("DRAIN_PER_TICK", "5"))   # сколько старых тиков досылать за 1 живой
SEED = os.getenv("SEED")
if SEED is not None:
    random.seed(int(SEED))

KILNS = ["K1", "K2", "K3", "K4"]
FIELDS = ["ts", "kiln", "feeder_hz", "kg_h", "gas_m3h", "temp_c", "o2_pct"]

# ===== выдуманная "физика" Vitreo Glazes =====
SETPOINT_C = 1420.0      # уставка температуры
KG_PER_HZ = 33.0         # 1 Гц загрузчика = 33 кг/ч
GAS_BASE = 20.0          # газ на "холостом ходу", м3/ч
GAS_PER_KG = 0.10        # доп. газ на каждый кг/ч
DEG_PER_M3 = 3.0         # лишний 1 м3/ч газа = +3 °C в равновесии
INERTIA = 0.05           # доля шага к равновесию за тик (печь тяжёлая)
GAS_GAIN = 0.01          # регулятор: м3/ч на каждый °C ошибки за тик
TRIP_PROB = 0.0002       # шанс отказа горелки за тик (~2 раза в сутки на печь)
TRIP_TICKS = 18          # отказ длится 18 тиков (~3 мин при 10 с)


def new_kiln_state():
    """Начальное состояние одной печи: уже прогрета и стабильна."""
    hz = random.choice([29.0, 30.0, 31.0])
    kg = hz * KG_PER_HZ
    gas = GAS_BASE + GAS_PER_KG * kg
    return {"hz": hz, "gas": gas, "temp": SETPOINT_C, "o2": 3.5, "trip": 0}


def step(s):
    """Один тик (~10 с) жизни печи. Меняет состояние s и возвращает показания."""
    # 1) оператор изредка меняет уставку загрузчика (ступенька)
    if random.random() < 0.0005:
        s["hz"] = min(34.0, max(26.0, s["hz"] + random.choice([-2, -1, 1, 2])))

    # 2) выпуск идёт за загрузчиком, с небольшим шумом
    kg_h = s["hz"] * KG_PER_HZ * random.gauss(1.0, 0.01)

    # 3) редкий отказ горелки: газ падает вдвое на ~3 минуты
    if s["trip"] == 0 and random.random() < TRIP_PROB:
        s["trip"] = TRIP_TICKS

    # 4) регулятор газа: холоднее уставки -> газа больше.
    #    Во время отказа регулятор "замораживаем" (anti-windup),
    #    иначе он накопит лишний газ и после ремонта печь перегреется.
    if s["trip"] > 0:
        gas_actual = s["gas"] * 0.5
        s["trip"] -= 1
    else:
        s["gas"] += GAS_GAIN * (SETPOINT_C - s["temp"])
        s["gas"] = min(200.0, max(40.0, s["gas"]))
        gas_actual = s["gas"]

    # 5) температура плавно тянется к равновесию (инерция печи)
    gas_needed = GAS_BASE + GAS_PER_KG * kg_h
    temp_eq = SETPOINT_C + DEG_PER_M3 * (gas_actual - gas_needed)
    s["temp"] += INERTIA * (temp_eq - s["temp"]) + random.gauss(0, 0.8)

    # 6) кислород: медленное блуждание вокруг 3.5 %
    s["o2"] += 0.05 * (3.5 - s["o2"]) + random.gauss(0, 0.03)
    s["o2"] = min(6.0, max(1.5, s["o2"]))

    return {
        "feeder_hz": round(s["hz"], 1),
        "kg_h": round(kg_h, 1),
        "gas_m3h": round(gas_actual, 1),
        "temp_c": round(s["temp"], 1),
        "o2_pct": round(s["o2"], 2),
    }


def dirty(row):
    """С вероятностью DIRT_RATE портим строку, как настоящий датчик."""
    if random.random() >= DIRT_RATE:
        return [row]
    kind = random.choice(["missing", "zero", "duplicate"])
    if kind == "missing":
        row["temp_c"] = ""
    elif kind == "zero":
        row["temp_c"] = 0.0
    else:
        return [row, dict(row)]
    return [row]


def write_tick(when, states):
    """Посчитать один тик всех печей на момент when и дописать в файл ЕГО часа."""
    ts = when.isoformat(timespec="seconds")
    out = OUT_DIR / f"kiln_readings_v2_{when:%Y%m%d%H}.csv"   # новый файл каждый час
    rows = []
    for kiln in KILNS:                               # КАЖДАЯ печь в каждый тик
        row = {"ts": ts, "kiln": kiln, **step(states[kiln])}
        rows.extend(dirty(row))

    new_file = not out.exists()
    with out.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    return ts


def last_landing_ts():
    """Последний ts, который генератор успел записать до остановки (или None)."""
    for f in sorted(OUT_DIR.glob("kiln_readings_v2_*.csv"), reverse=True):
        lines = f.read_text().strip().splitlines()
        if len(lines) > 1:                           # есть хоть одна строка кроме заголовка
            return datetime.fromisoformat(lines[-1].split(",")[0])
    return None


def missed_ticks(last, now, tick):
    """Тики между last и now, которых никто не записал (не старше BUFFER_MAX_H)."""
    oldest = max(last, now - timedelta(hours=BUFFER_MAX_H))
    out, t = [], oldest + tick
    while t < now:
        out.append(t)
        t += tick
    return out


def main():
    states = {k: new_kiln_state() for k in KILNS}   # память каждой печи (живые данные)
    tick = timedelta(seconds=INTERVAL_SEC)

    # --- буфер: какие тики мы "пропустили", пока были выключены ---
    start = datetime.now(timezone.utc)
    last = last_landing_ts()
    backlog = []
    if last is not None and start - last > 2 * tick:
        if start - last > timedelta(hours=BUFFER_MAX_H):
            print(f"[buffer]   down since {last:%Y-%m-%d %H:%M}, older than {BUFFER_MAX_H:g} h is lost")
        backlog = missed_ticks(last, start, tick)
        print(f"[buffer]   {len(backlog)} ticks to resend, {DRAIN_PER_TICK} per live tick")
    buf_states = {k: new_kiln_state() for k in KILNS}   # отдельная "память" для прошлого

    prev = None                                             # время предыдущего живого тика
    while True:
        now = datetime.now(timezone.utc)
        if prev is not None and now - prev > 2 * tick:        # часы прыгнули: процесс спал
            gap = missed_ticks(prev, now, tick)
            backlog.extend(gap)
            print(f"[buffer]   clock jump {now - prev}, +{len(gap)} ticks")
        ts = write_tick(now, states)                            # 1) сначала живые данные
        prev = now

        if backlog:                                             # 2) потом понемногу старые
            for t in backlog[:DRAIN_PER_TICK]:
                write_tick(t, buf_states)
            del backlog[:DRAIN_PER_TICK]
            if not backlog:
                print("[buffer]   drained")

        print(ts, " | ".join(f"{k} {states[k]['temp']:.0f}°C {states[k]['hz']:.0f}Hz" for k in KILNS),
              f"| backlog {len(backlog)}" if backlog else "")
        time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    main()
