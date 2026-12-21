"""Audit a dated Steam cohort from public search results and corresponding store pages."""

import argparse
import html
import json
from pathlib import Path
import re
from statistics import median
import time
import httpx

DEST = Path(__file__).resolve().parents[1] / "public/operator/comparables.json"
SEARCH = "https://store.steampowered.com/search/results/?query&start={}&count=100&sort_by=Released_DESC&tags=1664%2C4094%2C6129&category1=998&hidef2p=1&cc=us&l=english&infinite=1"


def clean(text):
    return " ".join(
        html.unescape(re.sub("<[^>]*>", " ", re.sub("(?is)<(script|style).*?</\\1>", "", text))).split()
    )


def fetch(url, path):
    if not path.exists():
        time.sleep(1)
        r = httpx.get(url, follow_redirects=True, timeout=25)
        r.raise_for_status()
        path.write_bytes(r.content)
    return path.read_text()


def snapshot(cache):
    records = {}
    queries = []
    for offset in range(0, 2000, 100):
        url = SEARCH.format(offset)
        queries.append(url)
        page = json.loads(fetch(url, cache / f"market{offset or ''}.dat"))["results_html"]
        for row in page.split("</a>"):
            visible = clean(row)
            date = re.search(r"Jun (\d+), 2026", visible)
            if not date:
                continue
            price = float(re.search(r"[$]([0-9]+\.[0-9]+)", visible)[1])
            if not 0 < price <= 4.99:
                continue
            game = re.search('data-ds-appid="(\\d+)"', row)[1]
            title = clean(re.search(r'<span class="title">(.*?)</span>', row)[1])
            url = f"https://store.steampowered.com/app/{game}/?cc=us&l=english"
            text = clean(fetch(url, cache / f"page{game}.dat"))
            summary = text.partition("All Reviews: ")[2][:100]
            if summary.startswith("No user reviews"):
                n = 0
            elif m := re.search(r"([\d,]+) user reviews", summary):
                n = int(m[1].replace(",", ""))
            else:
                raise ValueError(f"Review {game} manually. {summary}")
            records[game] = dict(
                title=title, release=f"2026-06-{int(date[1]):02d}", price=price, reviews=n, url=url
            )
        if re.search(r"(?:Mar|Apr|May) \d+, 2026", clean(page)):
            break
    values = [g["reviews"] for g in records.values()]
    return dict(
        query=queries,
        sample=list(records.values()),
        zero=values.count(0),
        median=median(values),
        total=len(values),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    result = snapshot(args.cache)
    print("Sample", result["total"], "Median", result["median"], "Zero", result["zero"])
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
