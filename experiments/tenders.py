"""Rebuild the small hand-reviewed sample or search new filings for review.
Use only feeds you may access. This is research software with no broker integration.
"""

import argparse
import datetime as dt
import html
import json
import os
import re
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "public/operator/tenders.json"
INDEX = "https://efts.sec.gov/LATEST/search-index"
ASOF = "2026-12-20"


def clean(raw):
    return " ".join(
        html.unescape(re.sub("<[^>]*>", " ", re.sub("(?is)<(script|style).*?</\\1>", "", raw)))
        .replace("\u200b", "")
        .split()
    )


def cutoff_clause(text):
    # Flag dated ownership requirements near an odd-lot definition before ordinary priority language.
    match = re.search(
        r"(?i)owned.{0,60}?(?:as of|on ).{0,50}?([A-Za-z]+ \d{1,2}, 20\d{2}).{0,178}?(?:fewer|less) than (?:an aggregate of )?100\b",
        text,
    )
    if not match:
        return None
    try:
        cutoff = dt.datetime.strptime(match[1], "%B %d, %Y").date().isoformat()
    except ValueError:
        return None
    return cutoff, text[max(0, match.start() - 120) : match.end() + 170]


def priority(text):
    if clause := cutoff_clause(text):
        return clause[1]
    for match in re.finditer(r"(?:less|fewer) than (?:an aggregate of )?100\b", text, re.IGNORECASE):
        i = match.start()
        excerpt = text[max(0, i - 140) : i + 315]
        if re.search(r"odd.?lot|prorat|priorit", excerpt, re.IGNORECASE):
            return excerpt
    return ""


def session_prices(payload, start, asof):
    d = payload["chart"]["result"][0]
    if d["meta"]["currency"] != "USD":
        raise ValueError("Unsupported currency")
    data = d["indicators"]["quote"][0]["close"]
    result = {}
    for t, v in zip(d["timestamp"], data, strict=True):
        day = dt.datetime.fromtimestamp(t, dt.UTC).date().isoformat()
        if v and start < day <= asof:
            result[day] = round(v, 4)
    return sorted(result.items())


def download(url, file):
    if not file.exists():
        agent = os.getenv("RESEARCH_USER_AGENT", "")
        if "@" not in agent:
            raise ValueError("Set RESEARCH_USER_AGENT to your name and contact email for EDGAR")
        if not httpx.URL(url).host.endswith(".sec.gov"):
            agent = "Latent public research"
        time.sleep(0.55)
        resp = httpx.get(url, headers={"User-Agent": agent}, timeout=35, follow_redirects=True)
        resp.raise_for_status()
        file.write_bytes(resp.content)
    return file.read_text(errors="replace")


def assemble(cache):
    out = []
    for row in json.loads((ROOT / "experiments/terms.json").read_text()):
        sym = row["ticker"]
        offer = clean(download(row["offer"], cache / f"offers{sym}.dat"))
        row["excerpt"] = priority(offer)
        clause = cutoff_clause(offer)
        if (clause[0] if clause else None) != row.get("ownBy"):
            raise ValueError("Recheck date conditions for " + sym)
        if not row["excerpt"]:
            raise ValueError("Review priority for " + sym)
        data = json.loads(download(row["history"], cache / f"p{sym}.dat"))
        prices = session_prices(data, row["filed"], ASOF)
        # Exclude the last week before the initially announced deadline, even on extensions.
        deadline = (dt.date.fromisoformat(row["expiry"]) - dt.timedelta(days=7)).isoformat()
        row["window"] = [q for q in prices if q[0] <= deadline][:10]
        if "result" in row:
            result = clean(download(row["result"], cache / f"qualified{sym}.dat"))
            if f"{row['final']:.2f}" not in result:
                raise ValueError("Review result for " + sym)
            row["exit"] = next(q for q in prices if q[0] > row["resolved"])
            if not row["window"]:
                raise ValueError("Missing quotes for " + sym)
        out.append(row)
    return dict(asof=ASOF, offers=out)


def replay(row, fee=25, bps=10, days=1):
    for day, entry in row["window"][:days]:
        if row.get("ownBy") and row["ownBy"] < day:
            continue
        cost = 99 * entry * (1 + bps / 10000) + fee
        if row["low"] * 99 <= cost:
            continue
        return dict(
            symbol=row["ticker"],
            entry=entry,
            day=day,
            floor=round(row["low"] * 99 - cost, 2),
            net=round(row["final"] * 99 - cost, 2) if "final" in row else None,
        )
    return None


def scan(cache, start, end):
    # Search for literal terms and extract the ownership clause for human assessment.
    seen = set()
    for offset in range(0, 10000, 100):
        params = dict(
            q='"odd lot"', forms="SC TO-I", dateRange="custom", startdt=start, enddt=end, **{"from": offset}
        )
        url = str(httpx.URL(INDEX, params=params))
        hits = json.loads(download(url, cache / f"search-{start}-{end}-{offset}.json"))["hits"]["hits"]
        for hit in hits:
            s = hit["_source"]
            name = hit["_id"].partition(":")[2]
            if s["form"] != "SC TO-I" or not re.fullmatch(r"[\w.-]+\.html?", name, re.IGNORECASE):
                continue
            key = s["adsh"]
            if key in seen:
                continue
            url = (
                f"https://www.sec.gov/Archives/edgar/data/{int(s['ciks'][0])}/{key.replace('-', '')}/{name}"
            )
            try:
                text = clean(download(url, cache / f"{key}-{name}"))
            except httpx.HTTPError as exc:
                print(json.dumps(dict(error=str(exc), url=url)))
                continue
            excerpt = priority(text)
            if not excerpt:
                continue
            seen.add(key)
            prices = list(dict.fromkeys(re.findall(r"\$\s?\d[\d,]*\.\d{2}\b", text[:4200])))
            print(
                json.dumps(
                    dict(
                        filed=s["file_date"],
                        issuer=s["display_names"][0],
                        accession=key,
                        url=url,
                        amounts_to_review=prices,
                        ownership_date_to_review=(cutoff_clause(text) or [None])[0],
                        clause=excerpt,
                    )
                ),
                flush=True,
            )
        if len(hits) < 100:
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=ROOT / "data" / "tender-cache")
    parser.add_argument("--scan", nargs=2, metavar=("START", "END"))
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    if args.scan:
        scan(args.cache, *args.scan)
    else:
        if args.rebuild:
            DEST.write_text(json.dumps(assemble(args.cache), indent=2) + "\n")
        sample = json.loads(DEST.read_text())["offers"]
        for days in (1, 10):
            print(f"{days} session window")
            for offer in sample:
                if signal := replay(offer, days=days):
                    print(signal)
