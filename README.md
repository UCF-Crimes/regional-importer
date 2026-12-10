# UCF Crimes regional importer

Imports public dispatch calls for Orlando PD and the Orange County Sheriff’s Office. The jobs use separate feeds and PostgreSQL tables, so each can run on its own schedule.

| Command | Source | PostgreSQL table |
| --- | --- | --- |
| `uv run src orlando` | [Orlando PD active calls XML](https://www1.cityoforlando.net/opd/activecalls/activecadpolice.xml) | `orlando_crimes` |
| `uv run src orange` | [OCSO Calls for Service](https://www.ocso.com/calls-for-service/) | `orange_crimes` |
| `uv run src backup` | Both regional tables | CSV snapshots under `backups/` |

## Setup

```sh
uv sync
cp config.example.ini config.ini
```

Dependencies are declared in `pyproject.toml` and pinned in `uv.lock` ([uv](https://docs.astral.sh/uv/)). `uv add <package>` adds one; Dependabot keeps the lock updated.

Use Python 3.11 or newer and fill in the existing PostgreSQL connection. The Orlando table uses `incident`, `date`, `description`, `location`, and `district`. The Orange County table uses `incident`, `entrytime`, `description`, `location`, `sector`, `zone`, and `rd`. The date columns hold the text timestamps used by Discord’s hourly queries.

## Scheduling

Run each agency command independently about every ten minutes. Each invocation fetches one snapshot and inserts or updates rows by incident number. You can run the backup command separately to retain the regional CSVs.

Run from the repository root or point the command to its INI file with `--config`.

Each command logs to stderr at INFO (`LOG_LEVEL=DEBUG` for more) and exits with status 1 if any feed row was skipped or any write failed. Under systemd each line carries its journal priority, so `journalctl -u <unit> -p warning` shows only problems. Tests: `uv run pytest`.

Adapted from the [regional loader in the UCF Crimes monorepo](https://github.com/UCF-Crimes/UCF-Crimes/blob/main/src/orlando_orange.py).
