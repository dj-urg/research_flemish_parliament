import json
import time
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from tqdm import tqdm

BASE_URL = "https://ws.vlpar.be/e/opendata"
IDS_FILE = Path(__file__).parent.parent / "discovery" / "meeting_ids_comm_cultuur_2014_2024.json"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "raw_meetings"
DELAY_SECONDS = 1  # polite delay between requests


def _make_session():
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=2, status_forcelist=[500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session


def fetch_xml(session, url):
    """Returns bytes on success, None on 204 No Content."""
    response = session.get(
        url,
        headers={"Accept": "application/xml;charset=UTF-8"},
        timeout=(30, 120),
    )
    if response.status_code == 204:
        return None
    response.raise_for_status()
    return response.content


def pdf_url_from_xml(xml_bytes):
    """Extract the transcript PDF URL from a meeting XML.

    Plenary sessions use <plenairehandelingen>; commission meetings use
    <commissiehandelingen> — check both so the same script handles either type.
    """
    root = ET.fromstring(xml_bytes)
    return (
        root.findtext(".//plenairehandelingen/pdffilewebpath")
        or root.findtext(".//commissiehandelingen/pdffilewebpath")
    )


def fetch_all_meetings():
    payload = json.loads(IDS_FILE.read_text())
    ids = payload["ids"]
    date_range = payload["date_range"]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # A meeting is fully done when both XML and PDF exist
    done_xml = {int(p.stem) for p in OUTPUT_DIR.glob("[0-9]*.xml")}
    done_pdf = {int(p.stem) for p in OUTPUT_DIR.glob("[0-9]*.pdf")}
    fully_done = done_xml & done_pdf
    to_fetch = [i for i in ids if i not in fully_done]

    print(f"Date range   : {date_range['from']} → {date_range['to']}")
    print(f"Total IDs    : {len(ids)}")
    print(f"Fully done   : {len(fully_done)}  |  To fetch: {len(to_fetch)}")

    if not to_fetch:
        print("Nothing to do — all meetings already downloaded.")
        return

    session = _make_session()
    errors = []

    for meeting_id in tqdm(to_fetch, desc="Fetching meetings", unit="meeting"):
        xml_path = OUTPUT_DIR / f"{meeting_id}.xml"
        pdf_path = OUTPUT_DIR / f"{meeting_id}.pdf"

        try:
            # 1. Meeting XML (metadata + PDF URL)
            if not xml_path.exists():
                xml = fetch_xml(session, f"{BASE_URL}/verg/{meeting_id}")
                if xml:
                    xml_path.write_bytes(xml)
                time.sleep(DELAY_SECONDS)
            else:
                xml = xml_path.read_bytes()

            # 2. Verbatim transcript PDF
            if not pdf_path.exists() and xml:
                url = pdf_url_from_xml(xml)
                if url:
                    resp = session.get(url, timeout=(30, 180))
                    resp.raise_for_status()
                    pdf_path.write_bytes(resp.content)
                    tqdm.write(f"  PDF {meeting_id}: {len(resp.content) // 1024} KB")
                else:
                    tqdm.write(f"  No PDF yet for {meeting_id}")
                time.sleep(DELAY_SECONDS)

        except Exception as e:
            tqdm.write(f"  ERROR {meeting_id}: {e}")
            errors.append(meeting_id)

    print(f"\nDone. Fetched: {len(to_fetch) - len(errors)}  |  Errors: {len(errors)}")
    if errors:
        print(f"Failed IDs (retry manually): {errors}")


if __name__ == "__main__":
    fetch_all_meetings()
