"""Convert Orange County Sheriff active calls to the existing database format."""

from datetime import datetime
from xml.etree.ElementTree import Element

from feeds import field

# The public Calls for Service page loads this XML endpoint.
URL = "https://www.ocso.com/wp-admin/admin-ajax.php?action=get_active_calls"
TABLE = "orange_crimes"
DATE_COLUMN = "entrytime"
DATE_FORMAT = "%m/%d/%Y %H:%M:%S"
BACKUP_FILE = "orange_backup.csv"
FEED_DATE_FORMATS = ("%m/%d/%y %I:%M %p", "%m/%d/%Y %I:%M:%S %p")


def _parse_entry_time(value: str) -> datetime:
    for date_format in FEED_DATE_FORMATS:
        try:
            return datetime.strptime(value, date_format)
        except ValueError:
            continue
    raise ValueError(f"Invalid Orange County entry time {value!r}.")


def parse_call(call: Element) -> dict[str, str]:
    """Map one Orange County call to its database columns."""
    timestamp = _parse_entry_time(field(call, "ENTRYTIME"))
    incident = call.attrib["INCIDENT"].strip()
    if not incident:
        raise ValueError("Incident number is blank.")
    return {
        "incident": f"{timestamp:%Y-%j}-{incident}",
        DATE_COLUMN: f"{timestamp.month}/{timestamp:%d/%Y %H:%M:%S}",
        "description": field(call, "DESC"),
        "location": field(call, "LOCATION"),
        "sector": field(call, "SECTOR"),
        "zone": field(call, "ZONE"),
        "rd": field(call, "RD"),
    }
