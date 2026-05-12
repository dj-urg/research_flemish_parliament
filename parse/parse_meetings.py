import csv
import re
import pdfplumber
import xml.etree.ElementTree as ET
from pathlib import Path
from tqdm import tqdm

RAW_DIR = Path(__file__).parent.parent / "data" / "raw_meetings"
OUTPUT_CSV = Path(__file__).parent.parent / "data" / "plenary_meetings_2025.csv"


def strip_html(text):
    return re.sub(r"<[^>]+>", " ", text or "").strip()


def extract_pdf_text(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        pages = [page.extract_text() or "" for page in pdf.pages]
    return " ".join(pages)


def parse_meeting(xml_path):
    tree = ET.parse(xml_path)
    root = tree.getroot()

    meeting_id = int(xml_path.stem)

    timestamp = (
        root.findtext(".//datumbegin")
        or root.findtext(".//datumagendering")
        or ""
    )

    voorzitter_el = root.find(".//voorzitter")
    author = ""
    if voorzitter_el is not None:
        voornaam = voorzitter_el.findtext("voornaam", "")
        naam = voorzitter_el.findtext("naam", "")
        author = f"{voornaam} {naam}".strip()

    # Full verbatim transcript from PDF; fall back to meeting description
    pdf_path = xml_path.with_suffix(".pdf")
    if pdf_path.exists():
        content = extract_pdf_text(pdf_path)
    else:
        omschrijving = root.findtext(".//omschrijving", "")
        content = strip_html(omschrijving)

    return {
        "id": meeting_id,
        "author": author,
        "timestamp": timestamp,
        "content": content,
    }


def parse_all():
    xml_files = sorted(
        p for p in RAW_DIR.glob("[0-9]*.xml")
    )
    if not xml_files:
        print(f"No XML files found in {RAW_DIR}\nRun fetch_meetings.py first.")
        return

    rows = []
    errors = []
    for xml_path in tqdm(xml_files, desc="Parsing meetings", unit="meeting"):
        try:
            rows.append(parse_meeting(xml_path))
        except Exception as e:
            tqdm.write(f"  ERROR {xml_path.name}: {e}")
            errors.append(xml_path.name)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "author", "timestamp", "content"])
        writer.writeheader()
        writer.writerows(rows)

    pdf_count = sum(1 for r in rows if r["content"] and len(r["content"]) > 500)
    print(f"Wrote {len(rows)} rows → {OUTPUT_CSV}")
    print(f"  {pdf_count} with full PDF transcript, {len(rows) - pdf_count} with description fallback")
    if errors:
        print(f"  Failed to parse: {errors}")


if __name__ == "__main__":
    parse_all()
