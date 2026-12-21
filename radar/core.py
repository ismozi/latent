"""Daily paper strategy. No broker credentials or order routing."""

import json
from datetime import date
from math import floor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N = 99


def days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def economics(price, offer, day, expiry, cfg):
    horizon = max(0, days(day, expiry)) + 5
    carry = horizon * cfg["rate"] / 36500
    friction = cfg["bps"] / 10000
    calc = price * N * (1 + friction + carry) + cfg["fee"]
    limit = (offer - (cfg["fee"] + cfg["minimum"]) / N) / (1 + friction + carry)
    return dict(
        gross=round((offer - price) * N, 2),
        cost=round(calc, 2),
        net=round(offer * N - calc, 2),
        limit=max(0, floor(limit * 100 + 1e-8) / 100),
        stress=round(price * N * 0.9 - calc, 2),
        days=horizon,
    )


def inspect(x, day, cfg):
    blocks = []
    metrics = {}
    if x.get("error") or not x.get("expiry"):
        blocks.append("Incomplete source data")
    else:
        left = days(day, x["expiry"])
        if left < 7:
            blocks.append("Deadline passed" if left < 0 else "Inside seven-day buffer")
        if x["dated"]:
            blocks.append("Prior ownership clause")
        if x["amendments"]:
            blocks.append("Review amendment")
        if not x["bars"]:
            blocks.append("No usable close")
        else:
            when, _, price = x["bars"][-1]
            metrics = economics(price, x["floor"], day, x["expiry"], cfg)
            if when <= x["filed"]:
                blocks.append("Await post-filing close")
            if days(when, day) > 4:
                blocks.append("Stale price")
            if metrics["cost"] > cfg["budget"]:
                blocks.append("Budget exceeded")
            if price > metrics["limit"] or metrics["net"] <= 0:
                blocks.append("Below required net")
    return dict(**x, **metrics, blocks=blocks)


def replay(cfg):
    out = []
    for x in json.loads((ROOT / "history.json").read_text()):
        event = dict(
            symbol=x["ticker"], offer=x["offer"], result=x["result"], status="No qualifying close"
        )
        out.append(event)
        if x.get("ownBy") and x["ownBy"] <= x["filed"]:
            event.update(status="Ownership cutoff")
            continue
        for i, (day, _, close) in enumerate(x["bars"][:10]):
            if days(day, x["expiry"]) < 7 or i + 1 >= len(x["bars"]):
                break
            m = economics(close, x["low"], day, x["expiry"], cfg)
            if close > m["limit"] or m["net"] <= 0 or m["cost"] > cfg["budget"]:
                continue
            tomorrow, opening, _ = x["bars"][i + 1]
            event.update(status="Missed limit", signal=day, close=close, limit=m["limit"])
            if days(tomorrow, x["expiry"]) < 7 or opening > m["limit"]:
                continue
            # Result data only enter the calculation after the simulated fill.
            actual = economics(opening, x["final"], tomorrow, x["resolved"], cfg)
            event.update(
                status="Settled",
                filled=tomorrow,
                opening=opening,
                payout=x["final"],
                net=actual["net"],
                stress=actual["stress"],
            )
            break
    return out


def settle(order, x, day):
    if order["state"] != "Queued":
        return order
    if (
        not x
        or x.get("error")
        or x["amendments"]
        or x.get("dated")
        or x.get("floor") != order["floor"]
        or x.get("expiry") != order["expiry"]
    ):
        return dict(order, state="Review required")
    if days(day, x["expiry"]) < 7 or days(order["created"], day) > 5:
        return dict(order, state="Expired")
    for when, opening, _ in sorted(x["bars"]):
        if when <= order["created"]:
            continue
        if opening > order["limit"]:
            return dict(order, state="Missed limit", day=when)
        return dict(
            order,
            state="Paper position",
            day=when,
            opening=opening,
            mark=x["bars"][-1][2],
            projected=economics(opening, x["floor"], when, x["expiry"], order["settings"])["net"],
        )
    return order
