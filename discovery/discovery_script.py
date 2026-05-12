import json
import requests
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://ws.vlpar.be/e/opendata"

# Each segment is (datumVan, datumTot, type, commId|None).
# The API enforces a maximum 5-year date range per request, so longer
# periods are split into multiple segments. Commission IDs change per
# legislature — look up historical IDs via GET /comm/vorige.
SEGMENTS = {
    "plen_2025": [
        ("01012025", "31122025", "plen", None),
    ],
    "comm_cultuur_2014_2024": [
        # 6th legislature — Commissie voor Cultuur, Jeugd, Sport en Media
        # ID 1053503, active 24 Sep 2014 → 25 May 2019
        ("01012014", "31122018", "comm", 1053503),
        ("01012019", "31122019", "comm", 1053503),
        # 7th legislature — same commission name, new ID
        # ID 1333053, active 9 Oct 2019 → 8 Jun 2024
        ("01012019", "31122023", "comm", 1333053),
        ("01012024", "31122024", "comm", 1333053),
    ],
}

# Change this to switch what is discovered
MODE = "comm_cultuur_2014_2024"
OUTPUT_FILE = Path(__file__).parent / f"meeting_ids_{MODE}.json"


def _make_session():
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=2, status_forcelist=[500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session


def discover_meetings(session, start_date_str, end_date_str, vtype, comm_id):
    """
    Returns IDs for one segment. Dates in ddMMyyyy format, e.g. '01012025'.
    vtype is 'plen' or 'comm'. comm_id is required when vtype is 'comm'.
    """
    params = {
        "datumVan": start_date_str,
        "datumTot": end_date_str,
        "type": vtype,
    }
    if comm_id is not None:
        params["idComm"] = comm_id

    response = session.get(
        f"{BASE_URL}/verg/zoek/datums",
        params=params,
        headers={"Accept": "application/xml;charset=UTF-8"},
        timeout=(30, 60),
    )
    response.raise_for_status()

    root = ET.fromstring(response.content)
    return [int(v.get("id")) for v in root.iter("vergadering") if v.get("id")]


if __name__ == "__main__":
    segments = SEGMENTS[MODE]
    session = _make_session()
    all_ids = []

    for start, end, vtype, comm_id in segments:
        label = f"commId={comm_id}" if comm_id else "plen"
        print(f"  Fetching {start} → {end}  [{label}]...", end=" ", flush=True)
        ids = discover_meetings(session, start, end, vtype, comm_id)
        print(f"{len(ids)} meetings")
        all_ids.extend(ids)

    # Deduplicate while preserving order
    seen = set()
    unique_ids = [i for i in all_ids if not (i in seen or seen.add(i))]

    date_range = {"from": segments[0][0], "to": segments[-1][1]}
    payload = {
        "generated_at": datetime.now().isoformat(),
        "mode": MODE,
        "date_range": date_range,
        "count": len(unique_ids),
        "ids": unique_ids,
    }
    OUTPUT_FILE.write_text(json.dumps(payload, indent=2))

    print(f"\nTotal unique meetings: {len(unique_ids)}")
    print(f"Saved to: {OUTPUT_FILE}")
