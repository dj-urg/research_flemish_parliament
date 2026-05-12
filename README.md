# Flemish Parliament — Plenary Meeting Corpus

Collects verbatim transcripts of all plenary sessions from the Vlaams Parlement
for a given year and exports them as a flat CSV ready for text analysis.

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
discovery/plenary_ids_2025.json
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
data/plenary_meetings_2025.csv
```

### Step 1 — Discover meeting IDs

```bash
python discovery/discovery_script.py
```

Calls `GET /verg/zoek/datums` with `type=plen` to get all plenary session IDs
for 2025 in one request. Saves results to `discovery/plenary_ids_2025.json`.

**2025 result:** 45 plenary sessions found.

### Step 2 — Fetch raw files

```bash
python fetch/fetch_meetings.py
```

For each meeting ID, fetches two files and saves them to `data/raw_meetings/`:

| File | API endpoint | Contains |
|---|---|---|
| `{id}.xml` | `GET /verg/{id}` | Chair (voorzitter), start time, agenda |
| `{id}.pdf` | PDF URL from XML | Full verbatim transcript (Woordelijk Verslag) |

The script is **resumable** — it skips IDs where both files already exist.
A polite 1-second delay is added between requests.

### Step 3 — Parse to CSV

```bash
python parse/parse_meetings.py
```

Reads each XML + PDF pair and writes one row per meeting to
`data/plenary_meetings_2025.csv`.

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
│   ├── discovery_script.py       # Step 1: find all plenary IDs
│   └── plenary_ids_2025.json     # Output: 45 IDs for 2025
├── fetch/
│   └── fetch_meetings.py         # Step 2: download XML + PDF per meeting
├── parse/
│   └── parse_meetings.py         # Step 3: extract fields → CSV
└── data/
    ├── plenary_meetings_2025.csv  # Final output
    └── raw_meetings/
        ├── {id}.xml               # Meeting metadata
        └── {id}.pdf               # Verbatim transcript PDF
```

## Dependencies

```bash
pip install requests pdfplumber tqdm
```

## Notes

- The API date format is `ddMMyyyy` (e.g. `01012025`).
- To collect a different year, change the date range in `discovery_script.py`
  and update the output filenames accordingly.
- Some recent sessions may not have a PDF yet (`plenairehandelingen` empty in XML);
  those rows fall back to the meeting description (`omschrijving`) as content.
- The API allows date ranges up to 5 years in a single request.
