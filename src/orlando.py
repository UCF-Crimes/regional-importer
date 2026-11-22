"""Convert Orlando PD active calls to the existing database format."""

from datetime import datetime
from xml.etree.ElementTree import Element

from feeds import field

URL = "https://www1.cityoforlando.net/opd/activecalls/activecadpolice.xml"
TABLE = "orlando_crimes"
DATE_COLUMN = "date"
DATE_FORMAT = "%m/%d/%Y %H:%M"
BACKUP_FILE = "orlando_backup.csv"


def parse_call(call: Element) -> dict[str, str]:
    """Map one Orlando PD call to its database columns."""
    report_date = datetime.strptime(field(call, "DATE"), DATE_FORMAT)
    return {
        "incident": call.attrib["incident"].strip(),
        DATE_COLUMN: f"{report_date.month}/{report_date:%d/%Y %H:%M}",
        "description": field(call, "DESC"),
        "location": field(call, "LOCATION"),
        "district": field(call, "DISTRICT"),
    }
