# kiln-pipeline

End-to-end data pipeline for a **fictional** ceramic-glaze plant, *Vitreo Glazes*:
a simulated kiln sensor stream plus two historical sources, loaded idempotently into
Postgres (raw → staging → mart) on a schedule and visualised in Metabase.
Everything runs locally with Docker Compose. **All data is synthetic.**

![Kiln overview dashboard](dashboards/kiln_overview/kiln_overview.png)

## Architecture

```mermaid
flowchart LR
    gen["generator<br/>Python, tick every 10 s"] -->|hourly CSV files| landing[("data/landing")]
    bf["backfill scripts<br/>legacy 2016–2023, bags 2024+"] --> landing
    cron["cron on host<br/>every minute"] --> etl["etl<br/>Python + SQL"]
    landing --> etl
    etl --> pg[("Postgres 16<br/>raw → staging → mart")]
    pg --> mb["Metabase<br/>dashboards"]
    pg --> ad["Adminer"]
```

| Source | Files | What |
|---|---|---|
| Live kiln readings | `kiln_readings_v2_YYYYMMDDHH.csv` | 4 kilns every 10 s: temperature, feeder Hz, gas, O₂, kg/h. Stateful model: thermal inertia, gas controller with anti-windup, operator setpoint steps, rare burner trips. ~1 % dirty rows on purpose. |
| Legacy system | `legacy_kiln_daily_YYYY.csv` | Daily summaries per kiln, 2016–2023. |
| Big bags + lab | `bags_*.csv`, `lab_*.csv` | Every bag filled since 2024 and its lab sample (pass/fail). |

## Layers

- **raw** – text exactly as in the CSV, plus `source_file` and `row_num`. Primary key `(source_file, row_num)`, so reloading a file never duplicates rows.
- **staging** – typed and validated. Rejected rows go to `staging.rejects` with a reason (`missing_temp`, `zero_temp`, `duplicate`, …), never silently dropped.
- **mart** – `kiln_hourly` (incremental upsert from a watermark), `kiln_daily` and `quality_daily` (full refresh).

## Engineering decisions

- **Idempotent, incremental loads.** A file manifest (`raw.file_log`) skips unchanged files by size without opening them and raises an error if a file *shrank* (replaced or truncated). For append-only files only the new rows are sent (row offset).
- **Hourly file rotation** gives every landing file a unique, immutable name – so a restarted generator can never be mistaken for an old file.
- **Late-arriving data.** While the pipeline is down, the generator buffers readings (24 h capacity, like a kiln controller) and re-sends them after live data. A plain watermark froze those older hours half-empty; the hourly mart now recomputes from *watermark − 24 h*, a lookback equal to the buffer capacity. `checks/mart_vs_staging_3h.sql` reconciles mart against staging hour by hour.
- **Schema evolution.** Generator v2 added `feeder_hz` and `gas_m3h`: an additive, idempotent migration (`ADD COLUMN IF NOT EXISTS`, nullable – `NULL` means "sensor did not exist yet"). It broke a view built on `SELECT *` (`CREATE OR REPLACE VIEW` cannot shift columns); fixed with `DROP` + `CREATE`, and the consumer was updated before the producer (deploy order).
- **Reconciliation** at the seam between the legacy system and the bag data (~0.3 % difference), with the source shown in the chart.
- **Honest metrics.** Weighted averages for fail %, output normalised by calendar days so a partial month does not look like a drop.
- **Operations.** `restart: unless-stopped` for long-running services, daily log files with 14-day retention, a macOS notification when ETL fails (throttled to one per 30 min), and a gap check using `LAG()` (`checks/gaps_24h.sql`).

### Incident: the first overnight test failed

The Mac rebooted in the evening, Docker Desktop did not start on login, and cron failed **250 times without anyone noticing**. Fixes: Docker Desktop autostart, the failure notification, and the gap check that shows exactly which hours are missing.

## Run it

Requires Docker Desktop.

```bash
git clone https://github.com/IvanShamin/kiln-pipeline.git && cd kiln-pipeline
cp .env.example .env                     # set your own password
docker compose up -d                     # postgres, adminer, generator, metabase
docker compose run --rm generator python backfill_legacy.py
docker compose run --rm generator python backfill_bags.py
scripts/run_etl.sh                       # one ETL run
```

Schedule it (host cron):

```
* * * * * /path/to/kiln-pipeline/scripts/run_etl.sh
```

| Service | URL |
|---|---|
| Metabase | http://localhost:3000 (connect to host `postgres`, port `5432`) |
| Adminer | http://localhost:8080 |
| Postgres | `localhost:5433` |

Dashboard card SQL lives in `dashboards/` (Metabase content itself is stored in a Docker volume, not in git).

## Repo layout

```
generator/    live generator + backfill scripts (own Docker image)
etl/          load.py: CSV -> raw, then runs sql/ in order
sql/          schema, migrations, staging and mart transforms
dashboards/   SQL of every Metabase card + screenshot
checks/       data-quality checks (gaps)
scripts/      run_etl.sh: cron wrapper (logs, retention, alert)
```

## Known limitations / next steps

- Host cron only runs while the Mac is awake; a real deployment would use an orchestrator.
- Metabase dashboards are not defined as code; `metabase:latest` is not pinned.
- Optional: an external cloud source (Neon Postgres) for business data.

## What I learned

- **SQL details matter.** A view defined with `SELECT *` broke after I added a column to its source table; `count(*)` and `count(col)` return different numbers; "no row" is not the same as zero.
- **Reconciliation at system boundaries.** When data moves from an old system to a new one, the seam has to be checked explicitly – that is where silent differences hide.
- **Logs must mean what they say.** A `skipped` counter kept counting rows that were never re-sent and looked like a problem where there was none. Misleading metrics hide real failures.
- **"Working" is not "reliable".** The first overnight test failed 250 times and nobody noticed. A failure nobody sees is worse than one that triggers an alert – "done" now includes monitoring.
- **Docker networking and storage.** Volumes keep data when a container is removed (e.g. a database); bind mounts share files with the host. Inside a container `localhost` is the container itself: other services are reached by name on the Compose network, the host via `host.docker.internal`.
