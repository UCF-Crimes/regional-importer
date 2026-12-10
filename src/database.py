"""Write regional dispatch data and CSV snapshots."""

import logging
import csv
from configparser import SectionProxy
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import psycopg2
from psycopg2 import sql

logger = logging.getLogger(__name__)


def connect(settings: SectionProxy):
    """Connect to the PostgreSQL database shared with the publishers."""
    return psycopg2.connect(
        host=settings["host"],
        port=settings.getint("port", fallback=None),
        dbname=settings["database"],
        user=settings["user"],
        password=settings["password"],
        connect_timeout=15,
    )


def save_calls(settings: SectionProxy, table: str, calls: list[dict[str, str]]) -> tuple[int, int]:
    """Insert or update calls by incident number and return success and error counts."""
    if not calls:
        return 0, 0

    columns = tuple(calls[0])
    table_name = sql.Identifier(table)
    update = sql.SQL("UPDATE {} SET {} WHERE incident = %(incident)s").format(
        table_name,
        sql.SQL(", ").join(
            sql.SQL("{} = {}").format(sql.Identifier(column), sql.Placeholder(column))
            for column in columns if column != "incident"
        ),
    )
    insert = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        table_name,
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(map(sql.Placeholder, columns)),
    )

    failed = 0
    with closing(connect(settings)) as connection, connection.cursor() as cursor:
        for call in calls:
            try:
                with connection:
                    # Serialize competing imports of one incident using the existing schema.
                    cursor.execute(
                        "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))",
                        (table, call["incident"]),
                    )
                    cursor.execute(update, call)
                    if not cursor.rowcount:
                        cursor.execute(insert, call)
            except (psycopg2.DataError, psycopg2.IntegrityError) as error:
                logger.warning("Could not save incident %s: %s: %s", call["incident"], type(error).__name__, error)
                failed += 1
    return len(calls) - failed, failed


def backup_table(
    settings: SectionProxy, table: str, date_column: str, date_format: str, destination: Path
) -> None:
    """Write a chronologically sorted CSV snapshot of one regional table."""
    with closing(connect(settings)) as connection, connection.cursor() as cursor:
        cursor.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(table)))
        columns = [column.name for column in cursor.description]
        rows = cursor.fetchall()
    date_index = columns.index(date_column)

    def timestamp(row):
        value = row[date_index]
        return datetime.strptime(value, date_format) if value else datetime.max

    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", newline="", dir=destination.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(("", *columns))
            for index, row in enumerate(sorted(rows, key=timestamp)):
                values = list(row)
                if values[date_index]:
                    values[date_index] = timestamp(row).isoformat(sep=" ")
                writer.writerow((index, *values))
            output.close()
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
