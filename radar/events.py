"""Small bounded SEC reader. Every extraction is unverified evidence for human review."""

import datetime as dt
import json
import re
from pathlib import Path

if __package__:
    from .feed import clean, get
else:
    from feed import clean, get
QUERIES = {
    "Merger": ("merger consideration", "PREM14A,DEFM14A", 60, 10),
    "Spin-off": ("distribution ratio", "10-12B,10-12B/A,8-K", 100, 5),
    "Rights": ("basic subscription", "497,424B3,424B5,N-2,8-K", 200, 6),
    "Fund tender": ('closed-end" "net asset value', "SC TO-I", 100, 6),
}
PATTERNS = {
    "Merger": [
        r"\$[\d,.]+ (?:per share )?in cash",
        r"cash election",
        r"exchange ratio",
        r"merger consideration",
    ],
    "Spin-off": [r"distribution ratio", r"for every [\w.]+ shares", r"fractional shares"],
    "Rights": [
        r"rights (?:to (?:purchase|subscribe)|offering)",
        r"basic subscription",
        r"over-?subscription privilege",
    ],
    "Fund tender": [
        r"\d+(?:\.\d+)?% (?:of (?:the |its )?)?(?:net asset value|NAV)",
        r"tender offer price",
        r"net asset value",
    ],
}


def snippet(text, kind):
    for pattern in PATTERNS[kind]:
        m = re.search(pattern, text, re.I)
        if m:
            return text[max(0, m.start() - 195) : m.end() + 250]
    return ""


def collect(cache):
    cache.mkdir(exist_ok=True, parents=True)
    today = dt.datetime.now(dt.UTC).date()
    result = []
    errors = []
    counts = {}
    for family, (query, forms, lookback, limit) in QUERIES.items():
        try:
            params = dict(
                q='"' + query + '"',
                forms=forms,
                dateRange="custom",
                startdt=str(today - dt.timedelta(days=lookback)),
                enddt=str(today),
            )
            data = get("https://efts.sec.gov/LATEST/search-index", params).json()["hits"]
            hits = data["hits"]
            if family == "Fund tender":
                for offset in (100, 200, 300, 400, 500):
                    if data["total"]["value"] <= offset:
                        break
                    hits.extend(
                        get(
                            "https://efts.sec.gov/LATEST/search-index", dict(params, **{"from": offset})
                        ).json()["hits"]["hits"]
                    )
            counts[family] = len(hits)
        except Exception as exc:
            errors.append(family + " search " + type(exc).__name__)
            continue
        seen = set()
        for h in sorted(hits, key=lambda h: h["_source"]["file_date"], reverse=True):
            x = h["_source"]
            name = x["display_names"][0]
            cik = int(x["ciks"][0])
            if cik in seen:
                continue
            if family in ["Merger", "Rights"] and x["file_type"] != x["form"]:
                continue
            if family == "Spin-off" and not x["file_type"].startswith("EX-99"):
                continue
            ticker = re.search(r"\(([A-Z]{1,6})(?:,|\))", name)
            if family == "Fund tender" and (
                not ticker or "fund" not in name.lower() and "trust" not in name.lower()
            ):
                continue
            if family == "Fund tender" and not re.search(
                "offer to purchase|a5i|a5v|a1a|a-1a|a1i\\.",
                h["_id"] + " " + str(x.get("file_description")),
                re.I,
            ):
                continue
            fn = h["_id"].split(":")[-1]
            if not re.fullmatch(r"[\w.-]+\.html?", fn, re.I) or not re.fullmatch("[0-9-]+", x["adsh"]):
                continue
            path = cache / (x["adsh"] + "-" + fn)
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{x['adsh'].replace('-', '')}/{fn}"
            seen.add(cik)
            try:
                if not path.exists():
                    text = clean(get(url).text)
                    path.write_text(text)
                evidence = snippet(path.read_text(), family)
                if evidence and not (
                    family == "Fund tender"
                    and not re.search(r"(?i)\d+(?:\.\d+)?% of .{0,55}(?:net asset value|NAV)", evidence)
                ):
                    result.append(
                        dict(
                            kind=family,
                            name=name.split(" (CIK")[0].strip(),
                            symbol=ticker[1] if ticker else "",
                            url=url,
                            date=x["file_date"],
                            form=x["form"],
                            excerpt=evidence,
                        )
                    )
            except Exception as exc:
                errors.append(name[:40] + " " + type(exc).__name__)
            if len(seen) >= limit:
                break
    return dict(rows=result, errors=errors, counts=counts)


# Share conversion ratios manually checked against these specific filings only.
VERIFIED = {
    "000119312526495955": ("PEBO", [(0, 1.11)]),
    "000114036126048033": ("HWC", [(0, 0.7463)]),
    "000114036126047703": ("CHRW", [(17.25, 0.0856), (30.25, 0), (0, 0.1992)]),
}


def enrich(records, folder):
    quotes = {}

    def close(symbol):
        if symbol not in quotes:
            source = get(
                "https://query1.finance.yahoo.com/v8/finance/chart/" + symbol,
                dict(interval="1d", range="3mo"),
            ).json()["chart"]["result"][0]
            if source["meta"]["symbol"] != symbol:
                raise ValueError("Quote mismatch")
            if __package__:
                from .feed import bars
            else:
                from feed import bars
            quotes[symbol] = [r for r in bars(source) if r[0] < str(dt.datetime.now(dt.UTC).date())][-1]
        return quotes[symbol]

    for row in records["rows"]:
        s = row["symbol"]
        e = row["excerpt"]
        if row["kind"] == "Rights":
            price = re.search(r"(?i)(?:at |price of )\$([\d.]+) per share", e)
            if price:
                row["subscription"] = price[1]
        if row["kind"] != "Merger" or not s:
            continue
        ref = row["url"].split("/")[-2]
        acq, legs = VERIFIED.get(ref, ("", []))
        if not legs:
            cash = re.search(r"\$(\d+\.\d\d) (?:per share )?in cash", e)
            if (
                not cash
                or not re.search("entitled to receive|will receive|acquisition of", e, re.I)
                or re.search("combination of|adjustment|proration|stock consideration", e, re.I)
            ):
                continue
            legs = [(float(cash[1]), 0)]
        try:
            day, _, px = close(s)
            date, _, other = close(acq) if acq else (day, 0, 0)
            if (dt.datetime.now(dt.UTC).date() - dt.date.fromisoformat(day)).days > 4:
                raise ValueError("Stale quote")
            if date != day:
                raise ValueError("Price dates differ")
            row.update(
                buyer=acq,
                quoteDate=day,
                price=px,
                buyerPrice=other,
                choices=[
                    dict(
                        cash=c,
                        ratio=r,
                        value=round(c + other * r, 4),
                        spread=round(100 * ((c + other * r) / px - 1), 3),
                    )
                    for c, r in legs
                ],
            )
            if len(legs) > 1:
                path = next(folder.glob("*-" + row["url"].split("/")[-1]))
                text = path.read_text()
                start = text.find("combination of $17.25")
                if start >= 0:
                    row["excerpt"] = text[start - 145 : start + 530]
        except Exception as exc:
            records["errors"].append(s + " quote " + type(exc).__name__)
    return records


if __name__ == "__main__":
    folder = Path("cache/sec")
    report = enrich(collect(folder), folder)
    Path("filings.json").write_text(json.dumps(report, indent=2))
    print(report["counts"], report["errors"])
    for x in report["rows"]:
        print(x["kind"], x["symbol"], x.get("price", ""))
