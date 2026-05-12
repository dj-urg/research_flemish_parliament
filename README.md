# Flemish Parliament — Meeting Corpus

Collects verbatim transcripts of plenary sessions or commission meetings from
the Vlaams Parlement and exports them as a flat CSV ready for text analysis.

## Data source

Vlaams Parlement Open Data API v2.8.23  
Base URL: `https://ws.vlpar.be/e/opendata`  
Docs: `https://ws.vlpar.be/e/opendata/api-docs`  
License: https://www.vlaamsparlement.be/dossiers/open-data

## Pipeline

```
discovery/discovery_script.py
        │
        ▼
discovery/meeting_ids_{MODE}.json
        │
        ▼
fetch/fetch_meetings.py
        │
        ▼
data/raw_meetings/{id}.xml   — meeting metadata (chair, timestamps)
data/raw_meetings/{id}.pdf   — verbatim transcript (Woordelijk Verslag)
        │
        ▼
parse/parse_meetings.py
        │
        ▼
data/plenary_meetings_2025.csv   (or rename per dataset)
```

### Step 1 — Discover meeting IDs

```bash
python discovery/discovery_script.py
```

Calls `GET /verg/zoek/datums` to collect meeting IDs for the configured
`MODE`. Results are saved to `discovery/meeting_ids_{MODE}.json`.

**Switching datasets** — edit the `MODE` variable at the top of
`discovery_script.py`:

| MODE | What it collects |
|---|---|
| `plen_2025` | All plenary sessions, 2025 |
| `comm_cultuur_2014_2024` | Commissie voor Cultuur, Jeugd, Sport en Media, 2014–2024 |

**API constraints:**
- Date ranges are capped at **5 years** per request. Longer periods are
  defined as multiple segments in `SEGMENTS` and merged automatically.
- Commission IDs change per legislature. The `SEGMENTS` config hardcodes
  the correct ID for each period (looked up via `GET /comm/vorige`).

**Commission IDs — Cultuur, Jeugd, Sport en Media:**

| Legislature | Period | Commission ID |
|---|---|---|
| 6th | 24 Sep 2014 – 25 May 2019 | `1053503` |
| 7th | 9 Oct 2019 – 8 Jun 2024 | `1333053` |
| 8th | 9 Oct 2024 – present | `1832492` |

**To add a new commission** — look up its ID:

```bash
python -c "
import requests, xml.etree.ElementTree as ET
r = requests.get('https://ws.vlpar.be/e/opendata/comm/huidige',
                 headers={'Accept': 'application/xml;charset=UTF-8'}, timeout=60)
for c in ET.fromstring(r.content).iter('commissie'):
    print(c.get('id'), '|', c.findtext('titel',''))
"
```

For historical IDs replace `/comm/huidige` with `/comm/vorige`.

### Step 2 — Fetch raw files

```bash
python fetch/fetch_meetings.py
```

Reads the IDs file produced in Step 1. For each meeting ID, fetches:

| File | API endpoint | Contains |
|---|---|---|
| `{id}.xml` | `GET /verg/{id}` | Chair (voorzitter), start time, agenda |
| `{id}.pdf` | PDF URL from XML | Full verbatim transcript (Woordelijk Verslag) |

The script is **resumable** — it skips IDs where both files already exist.
A polite 1-second delay is added between requests.

> To point the fetch script at a different IDs file, update `IDS_FILE`
> at the top of `fetch/fetch_meetings.py`.

### Step 3 — Parse to CSV

```bash
python parse/parse_meetings.py
```

Reads each XML + PDF pair and writes one row per meeting to
`data/plenary_meetings_2025.csv` (rename as needed).

## Output CSV columns

| Column | Source | Description |
|---|---|---|
| `id` | XML attribute | Vlaams Parlement meeting ID |
| `author` | `<voorzitter>` in XML | Chair of the session |
| `timestamp` | `<datumbegin>` in XML | Session start (ISO 8601) |
| `content` | PDF (all pages) | Full verbatim transcript text; falls back to `<omschrijving>` if no PDF available |

## Project structure

```
micheal_project/
├── discovery/
│   ├── discovery_script.py              # Step 1: find meeting IDs
│   ├── meeting_ids_plen_2025.json       # Plenary 2025 (45 sessions)
│   └── meeting_ids_comm_cultuur_2014_2024.json
├── fetch/
│   └── fetch_meetings.py                # Step 2: download XML + PDF
├── parse/
│   └── parse_meetings.py                # Step 3: extract fields → CSV
└── data/
    ├── plenary_meetings_2025.csv         # Final output (rename per dataset)
    └── raw_meetings/
        ├── {id}.xml                      # Meeting metadata
        └── {id}.pdf                      # Verbatim transcript PDF
```

## Dependencies

```bash
pip install requests pdfplumber tqdm
```
