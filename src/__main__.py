"""Import Orlando PD and Orange County Sheriff active calls."""

import argparse
from configparser import ConfigParser
from pathlib import Path
from xml.etree.ElementTree import ParseError

import psycopg2

import orange
import orlando
from database import backup_table, save_calls
from feeds import fetch_calls

SOURCES = {"orlando": orlando, "orange": orange}


def main(argv: list[str] | None = None) -> int:
    """Run one agency import or back up both regional tables."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", choices=(*SOURCES, "backup"))
    parser.add_argument("--config", type=Path, default=Path("config.ini"), help="Path to the INI configuration")
    options = parser.parse_args(argv)

    try:
        config = ConfigParser(interpolation=None)
        with options.config.open(encoding="utf-8") as config_file:
            config.read_file(config_file)
        settings = config["POSTGRESQL"] if config.has_section("POSTGRESQL") else config["postgresql"]

        if options.job == "backup":
            for source in SOURCES.values():
                destination = Path("backups") / source.BACKUP_FILE
                backup_table(settings, source.TABLE, source.DATE_COLUMN, source.DATE_FORMAT, destination)
                print(f"Backed up {source.TABLE} to {destination}.")
            return 0

        source = SOURCES[options.job]
        calls, skipped = fetch_calls(source.URL, source.parse_call)
        saved, failed = save_calls(settings, source.TABLE, calls)
    except (OSError, ParseError, KeyError, ValueError, psycopg2.Error) as error:
        parser.exit(1, f"{options.job} failed: {error}\n")

    print(f"{options.job} saved {saved} calls, skipped {skipped} feed rows, {failed} write errors.")
    return int(bool(skipped or failed))


if __name__ == "__main__":
    raise SystemExit(main())
