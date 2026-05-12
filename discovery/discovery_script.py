import json
import requests
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://ws.vlpar.be/e/opendata"
OUTPUT_FILE = Path(__file__).parent / "plenary_ids_2025.json"


def _make_session():
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=2, status_forcelist=[500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session


def discover_plenary_meetings(start_date_str, end_date_str):
    """
    Returns IDs of all plenary meetings in the given date range.
    Uses /verg/zoek/datums with type=plen to filter server-side (limited data).
    Dates must be in ddMMyyyy format, e.g. '01012025'.
    """
    url = f"{BASE_URL}/verg/zoek/datums"
    params = {
        "datumVan": start_date_str,
        "datumTot": end_date_str,
        "type": "plen",
    }
    headers = {"Accept": "application/xml;charset=UTF-8"}

    print(f"Fetching plenary meetings {start_date_str} → {end_date_str}...")

    session = _make_session()
    response = session.get(url, params=params, headers=headers, timeout=(30, 60))
    response.raise_for_status()

    root = ET.fromstring(response.content)
    plenary_ids = []

    for vergadering in root.iter("vergadering"):
        meeting_id = vergadering.get("id")
        plenary_ids.append(int(meeting_id))

    return plenary_ids


if __name__ == "__main__":
    start, end = "01012025", "31122025"
    ids = discover_plenary_meetings(start, end)

    payload = {
        "generated_at": datetime.now().isoformat(),
        "date_range": {"from": start, "to": end},
        "count": len(ids),
        "ids": ids,
    }
    OUTPUT_FILE.write_text(json.dumps(payload, indent=2))

    print(f"\nTotal plenary meetings found: {len(ids)}")
    print(f"Saved to: {OUTPUT_FILE}")
