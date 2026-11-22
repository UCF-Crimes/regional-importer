"""Fetch and parse public XML dispatch feeds."""

from collections.abc import Callable
from sys import stderr
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

USER_AGENT = "UCF-Crimes Regional Importer/1.0"
MAX_ATTEMPTS = 5


def _download(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urlopen(request, timeout=30) as response:
                return response.read()
        except (URLError, TimeoutError) as error:
            permanent_http_error = isinstance(error, HTTPError) and error.code < 500 and error.code != 429
            if permanent_http_error or attempt == MAX_ATTEMPTS:
                raise
            sleep(1)


def field(call: ElementTree.Element, name: str) -> str:
    """Read a feed field, allowing it to be blank."""
    return call.findtext(name, default="").strip()


def fetch_calls(
    url: str, parse_call: Callable[[ElementTree.Element], dict[str, str]]
) -> tuple[list[dict[str, str]], int]:
    """Return parsed calls and the number of malformed rows."""
    root = ElementTree.fromstring(_download(url))
    if root.tag != "CALLS":
        raise ValueError(f"Expected a CALLS feed, got {root.tag!r}.")

    calls = []
    skipped = 0
    for index, call in enumerate(root.findall("CALL"), start=1):
        try:
            record = parse_call(call)
            if not record["incident"]:
                raise ValueError("Incident number is blank.")
        except (KeyError, ValueError) as error:
            print(f"Skipping feed row {index}: {error}", file=stderr)
            skipped += 1
        else:
            calls.append(record)
    return calls, skipped
