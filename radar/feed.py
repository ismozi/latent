import datetime as dt
import html
import json
import os
import re
import time
from pathlib import Path

import httpx


def get(url, params=None):
    time.sleep(0.45)
    agent = (
        os.environ.get("RADAR_SEC_AGENT", "Latent public tender research (Python httpx)")
        if "sec.gov/" in url
        else "Latent market research"
    )
    r = httpx.get(url, params=params, headers={"User-Agent": agent}, timeout=16)
    r.raise_for_status()
    return r


def search(form, day):
    for start in range(0, 1000, 100):
        params = {
            "forms": form,
            "dateRange": "custom",
            "startdt": str(day - dt.timedelta(days=65)),
            "enddt": str(day),
            "from": start,
        }
        if form == "SC TO-I":
            params["q"] = '"odd lot"'
        hits = get("https://efts.sec.gov/LATEST/search-index", params).json()["hits"]["hits"]
        for h in hits:
            x = h["_source"]
            if x["form"] != form or not re.fullmatch(r"[0-9-]+", x["adsh"]):
                continue
            f = h["_id"].split(":")[-1]
            if not re.fullmatch(r"[\w.-]+\.html?", f, re.I):
                continue
            cik = int(x["ciks"][0])
            u = f"https://www.sec.gov/Archives/edgar/data/{cik}/{x['adsh'].replace('-', '')}/{f}"
            yield dict(issuer=x["display_names"][0], filed=x["file_date"], cik=cik, id=x["adsh"], url=u)
        if len(hits) < 100:
            return
    raise ValueError("Too many filings for one scan")


def clean(s):
    return " ".join(
        html.unescape(re.sub("<[^>]*>", " ", re.sub("(?is)<(script|style).*?</\\1>", "", s)))
        .replace("\u200b", "")
        .split()
    )


def terms(text):
    price = re.search(r"(?i)purchase price (?:of |not less than )?\$\s*(\d+\.\d{2})\b", text[:1200])
    expiry = re.search(r"(?i)expire.{0,200}?([A-Za-z]+ \d{1,2})\s*, (20\d\d)", text[:2000])
    odd = re.search(r"(?i)(?:less|fewer) than (?:an aggregate of )?100 shares", text)
    if not (price and expiry and odd and re.search("odd.?lot", text, re.I)):
        return {}
    dated = re.search(
        r"(?i)owned.{0,65}(?:as of|on ).{0,50}[A-Za-z]+ \d{1,2}, 20\d{2}.{0,190}(?:fewer|less) than (?:an aggregate of )?100",
        text,
    )
    return dict(
        floor=float(price[1]),
        expiry=str(dt.datetime.strptime(expiry[1] + " " + expiry[2], "%B %d %Y").date()),
        dated=bool(dated),
        clause=text[max(0, odd.start() - 135) : odd.end() + 250],
        heading=text[max(0, price.start() - 45) : expiry.end()],
    )


def bars(d):
    q = d["indicators"]["quote"][0]
    if d["meta"]["currency"] != "USD":
        raise ValueError("Non-USD prices")
    return [
        [str(dt.datetime.fromtimestamp(t, dt.UTC).date()), round(o, 4), round(c, 4)]
        for t, o, c in zip(d["timestamp"], q["open"], q["close"], strict=True)
        if o and c and o > 0 and c > 0
    ]


def scan():
    day = dt.datetime.now(dt.UTC).date()
    hits = list(search("SC TO-I", day))
    amended = list(search("SC TO-I/A", day))
    rows = []
    seen = set()
    for x in sorted(hits, key=lambda h: not bool(re.search(r"a-?1[ai]\.htm", h["url"], re.I))):
        m = re.search(r"\(([A-Z]{1,6})\)\s+\(CIK", x["issuer"])
        if not m or x["id"] in seen:
            continue
        x.update(
            symbol=m[1],
            amendments=list(
                {
                    a["id"]: a for a in amended if a["cik"] == x["cik"] and a["filed"] >= x["filed"]
                }.values()
            ),
            bars=[],
        )
        try:
            x.update(terms(clean(get(x["url"]).text)))
            if not x.get("expiry"):
                continue
            seen.add(x["id"])
            if x["expiry"] >= str(day):
                data = get(
                    "https://query1.finance.yahoo.com/v8/finance/chart/" + m[1],
                    {"interval": "1d", "range": "3mo"},
                ).json()["chart"]["result"][0]
                if data["meta"]["symbol"] != m[1]:
                    raise ValueError("Symbol mismatch")
                x["bars"] = [b for b in bars(data) if x["filed"] <= b[0] < str(day)]
        except (ValueError, KeyError, httpx.HTTPError, TypeError, IndexError) as exc:
            x["error"] = type(exc).__name__
        rows.append(x)
    return dict(
        at=dt.datetime.now(dt.UTC).isoformat(), documents=len(hits), amendments=len(amended), rows=rows
    )


if __name__ == "__main__":
    res = scan()
    print(
        [
            (
                x["symbol"],
                x.get("expiry"),
                x.get("floor"),
                len(x["amendments"]),
                x["bars"][-1:],
                x.get("error"),
            )
            for x in res["rows"]
        ]
    )
    Path(__file__).with_name("sample.json").write_text(json.dumps(res, indent=2))
