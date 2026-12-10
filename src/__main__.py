"""Import Orlando PD and Orange County Sheriff active calls."""

import argparse
import logging
from configparser import ConfigParser
from pathlib import Path
from xml.etree.ElementTree import ParseError

import psycopg2

import orange
import orlando
from database import backup_table, save_calls
from feeds import fetch_calls
from logging_setup import setup_logging

logger = logging.getLogger("regional_importer")

SOURCES = {"orlando": orlando, "orange": orange}


def main(argv: list[str] | None = None) -> int:
    """Run one agency import or back up both regional tables."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", choices=(*SOURCES, "backup"))
    parser.add_argument("--config", type=Path, default=Path("config.ini"), help="Path to the INI configuration")
    options = parser.parse_args(argv)
    setup_logging()

    try:
        config = ConfigParser(interpolation=None)
        with options.config.open(encoding="utf-8") as config_file:
            config.read_file(config_file)
        settings = config["POSTGRESQL"] if config.has_section("POSTGRESQL") else config["postgresql"]

        if options.job == "backup":
            for source in SOURCES.values():
                destination = Path("backups") / source.BACKUP_FILE
                backup_table(settings, source.TABLE, source.DATE_COLUMN, source.DATE_FORMAT, destination)
                logger.info("Backed up %s to %s", source.TABLE, destination)
            return 0

        source = SOURCES[options.job]
        calls, skipped = fetch_calls(source.URL, source.parse_call)
        saved, failed = save_calls(settings, source.TABLE, calls)
    except (OSError, ParseError, KeyError, ValueError, psycopg2.Error) as error:
        logger.error("%s failed: %s: %s", options.job, type(error).__name__, error)
        return 1

    log = logger.warning if skipped or failed else logger.info
    log("%s: saved %d calls, skipped %d feed rows, %d write errors", options.job, saved, skipped, failed)
    return int(bool(skipped or failed))


if __name__ == "__main__":
    raise SystemExit(main())
