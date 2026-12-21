"""Reference search for adjacent markets. Only explicit, visible search terms leave the app."""

import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

import httpx

API = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
CACHED = Path(__file__).parent / "awards.json"
TERMS = {
    "0": "interactive kiosk",
    "1": "musical instrument repair",
    "2": "embroidery services",
    "3": "printer maintenance",
    "4": "freight management",
    "5": "acoustical testing",
    "6": "animation services",
    "7": "vibration analysis",
    "8": "stage lighting",
}


def lookup(term):
    result = httpx.post(
        API,
        timeout=14,
        json={
            "filters": {"keywords": [term], "award_type_codes": ["A", "B", "C", "D"]},
            "fields": [
                "Award ID",
                "Awarding Agency",
                "Start Date",
                "Description",
                "Award Amount",
                "Recipient Name",
            ],
            "limit": 20,
            "page": 1,
            "sort": "Start Date",
            "order": "desc",
        },
    )
    result.raise_for_status()
    rows = []
    seen = set()
    for item in result.json()["results"]:
        description = (item.get("Description") or "").strip()
        award = item.get("generated_internal_id")
        if not award or not description or description[:90].lower() in seen:
            continue
        seen.add(description[:90].lower())
        rows.append(
            {
                "title": description[:240],
                "buyer": item.get("Awarding Agency"),
                "date": item.get("Start Date"),
                "amount": item.get("Award Amount"),
                "url": "https://www.usaspending.gov/award/" + quote(award, safe="") + "/",
            }
        )
        if len(rows) == 4:
            break
    return {"term": term, "asof": datetime.now(UTC).date().isoformat(), "awards": rows}


def snapshot():
    return json.loads(CACHED.read_text()) if CACHED.exists() else {}


if __name__ == "__main__":
    cache = snapshot()
    for mid, term in TERMS.items():
        if mid in cache and cache[mid]["term"] == term and cache[mid]["awards"]:
            continue
        try:
            cache[mid] = lookup(term)
            print(mid, term, len(cache[mid]["awards"]), flush=True)
            CACHED.write_text(json.dumps(cache, indent=2) + "\n")
        except (httpx.HTTPError, ValueError) as exc:
            print(term, exc, flush=True)
