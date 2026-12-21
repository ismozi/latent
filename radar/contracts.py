"""Evidence mining, untrusted formula proposals and finite counterexample search."""

import ast
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import threading
import time
from collections import Counter
from datetime import UTC, date, datetime
from fractions import Fraction
from pathlib import Path

if __package__:
    from . import feed
else:
    import feed

ROOT = Path(__file__).parent.resolve()
HOME = Path(os.getenv("LATENT_RESEARCH_DIR", ROOT / "cache")) / "contracts"
MODEL = os.getenv("CONTRACT_MODEL", "")
NODE = os.getenv("CONTRACT_NODE") or shutil.which("node")
PROBE = """Find one surprising threshold or discontinuity in the amount received or paid. Translate it into one executable arithmetic expression. Use q for units held, x for a market price or rate. Use only numbers in the text, + - * /, max, min, ceil, floor and Python conditional expressions. Express percentages as decimals. No assignment, no words in the formula. Compare with a naive expression that omits one constraint. In at most 15 words each define q and x, then give a falsification test. Reply with JSON {"formula":"...","naive":"...","meaning":"...","test":"..."}.
Evidence:
"""


def key(s):
    return hashlib.sha256(s.encode()).hexdigest()


def window(doc, start, end):
    return {k: doc[k] for k in ["date", "url", "form"]} | dict(start=start, quote=doc["text"][start:end])


def excerpt(doc, pattern, left=0, right=0):
    m = re.search(pattern, doc["text"], re.I)
    if m:
        return window(doc, max(0, m.start() - left), m.end() + right)


# Score unexpected combinations independently of the type of transaction.
words = re.compile(r"[a-zA-Z]{4,}")


def terms(s):
    return set(w.lower() for w in words.findall(s)) - set(
        "that have this were with other they from which such their than each been will shall these under upon there company date shares share stock".split()
    )


def chunks(doc):
    txt = doc["text"][:2000000]
    for m in re.finditer(r".+?(?:[.!?](?=\s|$)|$)", txt):
        if 45 <= len(m[0]) <= 850 and re.search(r"\d|\$|percent|\b(?:one|two|three|half)\b", m[0], re.I):
            yield window(doc, m.start(), m.end())


def mine(docs, counts=None):
    pool = []
    for i, d in enumerate(docs):
        for c in chunks(d):
            s = c["quote"]
            if re.search(r"(?i)\b(telephone|washington|forward.looking|incorporated by reference)\b", s):
                continue
            vocab = terms(s)
            if not vocab:
                continue
            score = sum(1 / (1 + (counts or {}).get(w, 0)) for w in vocab) / len(vocab)
            score += 1.3 * bool(re.search(r"\$\s*\d|\d\s*%|\d\.\d", s))
            score += sum(
                bool(re.search(p, s, re.I))
                for p in [
                    r"\b(?:except|unless|subject to|provided that|if|however|otherwise)\b",
                    r"\b(?:per|each|every|number of)\b",
                    r"\b(?:payable|receive|purchase|price|convert|payment|pay|exchange|entitled|deliver|issued)\b",
                    r"\b(?:greater|lesser|exceed\w*|below|minimum|maximum|rounded|instead|at least|up to|between|more than|less than)\b",
                ]
            )
            pool.append((score, i, c, vocab))
    ranked = sorted(pool, key=lambda x: -x[0])
    if not ranked:
        return []
    result = []
    for _ in range(3):
        best = None
        for score, i, c, vocab in ranked:
            if any(
                len(vocab & v) / len(vocab | v) > 0.65 or (i == j and abs(c["start"] - r["start"]) < 80)
                for _, j, r, v in result
            ):
                continue
            if result:
                common = vocab & result[0][3]
                if len(common) < 2:
                    continue
                score += len(common) ** 0.5 + 0.95 * (i != result[0][1])
            if not best or score > best[0]:
                best = score, i, c, vocab
        if not best:
            break
        result.append(best)
    return [r for _, _, r, _ in result]


def prompt(ev):
    return PROBE + "\n".join(c["quote"] for c in ev)[:3800]


def primary(rows, base):
    out = {}
    for r in rows:
        if not r.get("symbol"):
            continue
        m = re.fullmatch(r"https://www.sec.gov/Archives/edgar/data/(\d+)/(\d{18})/([\w.-]+)", r["url"])
        if not m:
            continue
        acc = m[2]
        p = base / (acc[:10] + "-" + acc[10:12] + "-" + acc[12:] + "-" + m[3])
        if p.exists():
            out[r["symbol"]] = dict(r, text=p.read_text(), cik=m[1])
    return out


# Only evaluate arithmetic trees. No Python bytecode, attribute access or user calls.
FUN = {
    "min": (min, 2),
    "max": (max, 2),
    "floor": (math.floor, 1),
    "ceil": (math.ceil, 1),
    "abs": (abs, 1),
}
OPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: Fraction(a, b),
    ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b,
    ast.GtE: lambda a, b: a >= b,
    ast.Eq: lambda a, b: a == b,
}


def compile_rule(expr):
    if not isinstance(expr, str) or len(expr) > 180 or not re.fullmatch("[a-z0-9 .,()*/+<>=-]+", expr):
        raise ValueError("Use a short arithmetic expression.")
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, ValueError):
        raise ValueError("Invalid expression.")
    if len(list(ast.walk(tree))) > 75:
        raise ValueError("Expression too large.")
    constants = set()

    def build(t):
        if isinstance(t, ast.Name) and t.id in ("q", "x"):
            return (lambda q, x: q) if t.id == "q" else (lambda q, x: x)
        if isinstance(t, ast.Constant) and type(t.value) in (int, float):
            token = ast.get_source_segment(expr.strip(), t)
            if not re.fullmatch(r"\d{0,10}\.?\d{0,10}", token):
                raise ValueError("Use small decimal constants.")
            n = Fraction(token)
            constants.add(n)
            return lambda q, x: n
        if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.USub):
            f = build(t.operand)
            return lambda q, x: -f(q, x)
        if isinstance(t, ast.BinOp) and type(t.op) in OPS:
            a, b, op = build(t.left), build(t.right), OPS[type(t.op)]
            return lambda q, x: op(a(q, x), b(q, x))
        if (
            isinstance(t, ast.Call)
            and isinstance(t.func, ast.Name)
            and t.func.id in FUN
            and not t.keywords
        ):
            fun, n = FUN[t.func.id]
            if len(t.args) != n:
                raise ValueError("Wrong argument count.")
            args = [build(z) for z in t.args]
            return lambda q, x: fun(*(arg(q, x) for arg in args))
        if isinstance(t, ast.IfExp) and isinstance(t.test, ast.Compare) and len(t.test.ops) == 1:
            op = OPS.get(type(t.test.ops[0]))
            if op:
                a, b, yes, no = map(build, (t.test.left, t.test.comparators[0], t.body, t.orelse))
                return lambda q, x: (yes if op(a(q, x), b(q, x)) else no)(q, x)
        raise ValueError(
            "Allowed variables are q and x. Use arithmetic, min, max, floor, ceil, abs or a simple conditional."
        )

    return build(tree.body), constants


def sample(formula, naive, q=99, x=1, limit=1000, fraction=False, entry=None, cost=0):
    if fraction and not 0 <= x <= 1:
        raise ValueError("Choose a fraction from 0 to 1.")
    f, _ = compile_rule(formula)
    g, _ = compile_rule(naive)
    v = Fraction(str(x))

    def point(i, j):
        actual = f(i, j)
        base = g(i, j)
        if max(abs(actual), abs(base)) > 10**15:
            raise ValueError("Output too large.")
        return dict(q=i, x=float(j), rule=float(actual), base=float(base), delta=float(actual - base))

    try:
        here = point(q, v)
        sweep = [point(i, v) for i in range(1, limit + 1)]
        grid = [point(q, Fraction(i, 200) if fraction else v * i / 100) for i in range(1, 201)]
    except ArithmeticError:
        raise ValueError("Undefined arithmetic in the scenario range.")

    def summary(rows, axis):
        bends = []
        for a, b, c in zip(rows, rows[1:], rows[2:]):
            if not math.isclose(
                c["rule"] - b["rule"], b["rule"] - a["rule"], rel_tol=1e-9, abs_tol=1e-9
            ):
                bends.append(b[axis])
        return dict(
            first=next((r for r in rows if r["delta"]), None),
            largest=max(rows, key=lambda r: abs(r["delta"])),
            bends=bends[:6],
            trace=rows[:200],
        )

    answer = dict(point=here, count=limit + 200, quantity=summary(sweep, "q"), market=summary(grid, "x"))
    if entry is not None:
        basis = entry + cost
        stress = None
        if fraction:
            shock = max(0, v - Fraction(3, 100))
            stress = dict(x=float(shock), net=point(q, shock)["rule"] - basis * q)
        answer["paper"] = dict(
            stress=stress,
            net=here["rule"] - basis * q,
            ceiling=here["rule"] / q - cost,
            first=next((r["q"] for r in sweep if r["rule"] > basis * r["q"] + 1e-9), None),
            positive=sum(r["rule"] > basis * r["q"] + 1e-9 for r in sweep),
        )
    return answer


def validate(answer, ev):
    try:
        obj = json.loads(answer.strip().removeprefix("```json").strip("` \n"))
        if not all(isinstance(obj[k], str) for k in ["formula", "naive", "meaning", "test"]):
            raise ValueError("Missing fields")
        nums = {Fraction(0), Fraction(1)}
        quote = " ".join(c["quote"] for c in ev).replace(",", "")
        for num, pct in re.findall(r"(\d{1,12}(?:\.\d{1,10})?)\s*(%?)", quote):
            nums.add(Fraction(num) / (100 if pct else 1))
        for i, w in enumerate("zero one two three four five six seven eight nine ten".split()):
            if re.search(r"\b" + w + r"\b", quote, re.I):
                nums.add(Fraction(i))
        for label in ["formula", "naive"]:
            _, constants = compile_rule(obj[label])
            if constants - nums:
                raise ValueError("Uncited numeric input")
        if not re.search(r"\b[qx]\b", obj["formula"]):
            raise ValueError("No variable exposure")
        if "rounded down" in quote.lower() and "ceil" in obj["formula"]:
            raise ValueError("Rounding direction conflicts with excerpt")
        s = sample(obj["formula"], obj["naive"], x=2, limit=200)
        if not any(s[k]["first"] for k in ("quantity", "market")):
            raise ValueError("No counterexample on test grid")
        return {k: obj[k][:600] for k in ("formula", "naive", "meaning", "test")}
    except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError) as e:
        return dict(rejected=str(e)[:125])


def find(docs, pattern):
    return next((x for d in docs if (x := excerpt(d, pattern))), None)


def arithmetic_words(text, variable):
    """Parse nested legal prefix arithmetic, without executing generated text."""
    source = re.sub(r"\([A-Za-z0-9]{1,4}\)\s*", "", text.lower()).replace(",", "").strip()
    operators = {
        "the product of ": ("*", "and "),
        "the difference between ": ("-", "and "),
        "the sum of ": ("+", "and "),
        "the greater of ": ("max", "and "),
        "the lesser of ": ("min", "and "),
        "the quotient obtained by dividing ": ("/", "by "),
    }

    def read(rest, level=0):
        if level > 8:
            raise ValueError("Excessive depth")
        for prefix, (op, sep) in operators.items():
            if rest.startswith(prefix):
                a, tail = read(rest[len(prefix) :], level + 1)
                if not tail.startswith(sep):
                    raise ValueError("Missing operand")
                b, tail = read(tail[len(sep) :], level + 1)
                return (f"{op}({a},{b})" if op.isalpha() else f"({a}{op}{b})"), tail
        if rest.startswith(variable.lower()):
            return "x", rest[len(variable) :].lstrip()
        n = re.match(r"\$?(\d+(?:\.\d+)?)(% of )?", rest)
        if not n:
            raise ValueError("Unsupported term")
        if n[2]:
            value, tail = read(rest[n.end() :], level + 1)
            return f"({n[1]}/100*{value})", tail
        return n[1], rest[n.end() :].lstrip()

    formula, tail = read(source)
    if tail:
        raise ValueError("Unparsed qualifier")
    compile_rule(formula)
    return formula


def grounded(docs):
    """Independently derived controls, separate from model guesses."""
    src = docs[0]
    results = []

    def add(title, formula, naive, meaning, test, q, x, ev, unit, **more):
        results.append(
            dict(
                title=title,
                formula=formula,
                naive=naive,
                meaning=meaning,
                test=test,
                q=q,
                x=x,
                evidence=[c for c in ev if c],
                unit=unit,
                origin="Clause check",
                **more,
            )
        )

    a = find(
        docs,
        r"(?:the )?subscription price per share will equal the (?:greater|lesser) of \$\d+(?:\.\d+)? and \d+(?:\.\d+)?% of [^.]{5,290}",
    )
    if a:
        m = re.search(r"(greater|lesser) of \$([\d.]+) and ([\d.]+)%", a["quote"], re.I)
        op = "max" if m[1].lower() == "greater" else "min"
        rate = float(m[3]) / 100
        if rate:
            ref = find(docs, r"On [A-Za-z]+ \d+, \d{4}, the closing price [^$]{1,130}\$\d+\.\d+")
            x = float(ref["quote"].split("$")[-1]) if ref else float(m[2])
            add(
                "When a discount disappears",
                f"{op}({m[2]}, {rate}*x)",
                f"{rate}*x",
                "Subscription cost per new share vs the percentage alone. x is the contractual reference price. "
                + (
                    "The default uses a single close as a hypothetical input, not the measured average."
                    if ref
                    else "The default is illustrative."
                ),
                f"The pricing branch changes at USD {float(m[2]) / rate:.5f}. Compare against the actual averaging window and subsequent pricing notice. A lower market price can make exercise uneconomic.",
                1,
                x,
                [a, ref],
                "USD / share",
            )
    issue = find(
        docs, r"Each Stockholder will receive one Right for each outstanding Share[^.]{0,175}\."
    )
    ratio = find(docs, r"For every \w+ \(\d+\) Rights [^.]{0,100}buy one \(1\) new Share\.")
    rounding = find(
        docs,
        r"(?:Accordingly, )?the number of Rights [^.]{0,170}rounded (?:up|down) to the nearest whole number of Rights evenly divisible by \w+\.",
    )
    if issue and ratio and rounding:
        n = int(re.search(r"\((\d+)\)", ratio["quote"])[1])
        word = rounding["quote"].lower().split()[-1].strip(".")
        if n > 0 and word in {
            str(n),
            ("zero one two three four five six seven eight nine ten".split() + [""])[min(n, 11)],
        }:
            op = "ceil" if "rounded up" in rounding["quote"].lower() else "floor"
            cost = find(docs, r"The subscription price per Share [^.]{0,160}% of NAV [^.]{0,140}\.")
            add(
                "Rounding before exercise",
                f"{op}(q/{n})",
                f"floor(q/{n})" if op == "ceil" else f"q/{n}",
                f"New shares you may buy for q eligible shares at one record holder. One right per share, rounded to a multiple of {n}, then divided by {n}. x is unused.",
                "Verify the final record date, aggregation by your broker and dilution. An extra entitlement still requires payment. "
                + (cost["quote"] if cost else ""),
                4,
                1,
                [issue, rounding, ratio, cost],
                "shares",
            )
    right = find(
        docs,
        r"Each basic subscription right will entitle [^.]{0,55}purchase \d+\.\d+ shares [^$]{1,140}\$\d+\.\d+ per whole share",
    )
    down = find(
        docs,
        r"The (?:total number of shares|shares of common stock issuable) [^.]{0,300}rounded down to the nearest whole number\.",
    )
    if right and down:
        mult = re.search(r"purchase ([\d.]+)", right["quote"], re.I)[1]
        add(
            "Rounding after exercise",
            f"floor(q*{mult})",
            f"q*{mult}",
            "Basic exercise only. q is the number of rights exercised together. x is unused. The baseline allows fractions.",
            "Check ownership limits, eligibility, dilution, and whether other subscriptions are aggregated before rounding.",
            5,
            1,
            [right, down],
            "shares",
        )
    clause = find(
        docs,
        r"all Cash Election Shares of each holder.{0,800}?fractions of Cash Election Shares to be rounded down.{0,210}?remaining number.{0,165}?Stock Consideration\.",
    )
    cond = find(
        docs,
        r"If the aggregate Cash Consideration payable.{0,350}?exceeds the Maximum Cash Election Consideration.{0,48}",
    )
    values = find(
        docs,
        r"a combination of \$\d+\.\d+ in cash and [\d.]+ of a share.{0,360}?\$\d+\.\d+ in cash.{0,150}?\d+\.\d+ of a share.{0,98}?stock consideration",
    )
    if clause and cond and values and src.get("buyerPrice"):
        cash, ratio, full, stock = re.search(
            r"\$([\d.]+) in cash and ([\d.]+) of a share.*?\$([\d.]+) in cash.*?(\d+\.\d+) of a share",
            values["quote"],
            re.I,
        ).groups()
        fraction = find(
            docs, r"In lieu of fractional shares, each holder.{0,1120}?nearest one thousandth.{0,136}"
        )
        f = f"floor(q*x)*{full}+(q-floor(q*x))*{stock}*{src['buyerPrice']}"
        g = f"q*(x*{full}+(1-x)*({cash}+{ratio}*{src['buyerPrice']}))"
        add(
            "Cash election can deliver only stock",
            f,
            g,
            f"Cash oversubscribed under §3.2(a)(i)(A). q is the record holder’s cash election. x is the assumed fill fraction from 0 to 1. Value the remainder at the {src['quoteDate']} {src['buyer']} close of USD {src['buyerPrice']}. The old estimate gave the remainder the standard mix.",
            "Verify the aggregate cash pool, dissenters and broker allocation. Stock is marked before settlement. Fractional shares settle in cash under §3.1(d) at a different observation time. A deal break can wipe out the spread.",
            1,
            0.6,
            [values, cond, clause, fraction],
            "USD total",
            entry=src["price"],
            fee=0.15,
            domain="fraction",
        )
    terms = find(
        docs,
        r"Assuming a Distribution Ratio of 1\.0 to 1\.0, the number of .{1,160}?subject to the .{0,65}?Warrant would be equal to the quotient obtained by dividing .{1,310}? by \(ii\) the [\w ]+?Closing Price\.",
    )
    if terms:
        variable = re.search(r"by \(ii\) (the [\w ]+?Closing Price)\.", terms["quote"], re.I)[1]
        gate = find(
            docs,
            r"If "
            + re.escape(variable)
            + r" is greater than \$[\d.]+, .{1,270}?receive the .{1,40}?Warrant.{0,96}?\.",
        )
        owner = find(
            docs,
            r"On [\w ,]+?, [\w ]+ issued a warrant .{0,380}?Warrantholder.{0,265}?exercise price of \$\d+\.\d+ per share",
        )
        timing = find(docs, r"For these purposes, the .{1,48}?Closing Price.{0,200}?Distribution Date\.")
        if gate and timing:
            strike = re.search(r"\$([\d.]+),", gate["quote"])[1]
            try:
                formula = arithmetic_words(
                    re.split(r"equal to ", terms["quote"], flags=re.I)[-1][:-1], variable
                )
                if strike in formula and "x" in formula:
                    add(
                        "A warrant changes size at the price threshold",
                        f"{formula} if x > {strike} else 0",
                        "0",
                        "Potential shares covered by a separate warrant under the illustrative 1-for-1 distribution. x is the when-issued close before distribution. q is unused. Compare with no new warrant.",
                        "Only the specified warrantholder can benefit. Check the final distribution ratio, assignment, vesting and exercise. These are theoretical units before rounding, not shares issued or a return to public holders.",
                        1,
                        round(float(strike) * 1.17, 2),
                        [owner, terms, timing, gate],
                        "warrant shares",
                    )
            except ValueError:
                pass
    transfer = find(
        docs,
        r"as a result of .due bill. trading procedures, if you sell shares .{0,120}?after the Record Date but before the ex-dividend date.{0,340}?purchaser continues to hold the shares through the ex-dividend date\.",
    )
    if transfer:
        add(
            "The record holder can lose the rights",
            "q if x >= 1 else 0",
            "q",
            "q is the number of shares sold after the record date. For the seller, set x to 0 for a sale before the ex-date or 1 for holding through it. Count shares retaining rights, not new shares purchasable.",
            "Timing test only. Verify final trading dates, any extensions, delivery and broker procedures. The buyer must hold through the ex-date.",
            100,
            0,
            [transfer],
            "eligible shares",
            domain="binary",
        )
    # Independent, fully consumed prefix arithmetic can occur outside the known transactions.
    if not results:
        for doc in docs:
            for c in chunks(doc):
                m = re.search(
                    r"(?i)\b(?:equals?|equal to|be) (the (?:lesser of|greater of|product of|sum of|quotient obtained by dividing|difference between) .{1,600})[.]$",
                    c["quote"],
                )
                if not m:
                    continue
                for variable in (
                    "the closing price",
                    "the market price",
                    "the reference price",
                    "the trading price",
                    "the average price",
                    "NAV",
                    "VWAP",
                ):
                    if variable.lower() not in m[1].lower():
                        continue
                    try:
                        f = arithmetic_words(m[1], variable)
                    except ValueError:
                        continue
                    if "x" in f:
                        add(
                            "Nested price formula",
                            f,
                            "x",
                            f"x represents {variable}. Compare the quoted expression with the unadjusted input. q is unused.",
                            "Check for caps, exceptions and later amendments outside this sentence. Confirm the output unit.",
                            1,
                            10,
                            [c],
                            "formula units",
                        )
                        return results
    return results


# Same issuer and a nearby date are only retrieval hints. Never merge terms
# across automatically retrieved documents into the control calculation.
def exhibits(already, limit=8):
    """Sample legal exhibits with no payoff, product or sector keywords."""
    from datetime import timedelta

    now = datetime.now(UTC).date()
    params = dict(
        q='"shall"',
        forms="8-K",
        dateRange="custom",
        startdt=str(now - timedelta(days=7)),
        enddt=str(now),
    )
    hits = feed.get("https://efts.sec.gov/LATEST/search-index", params).json()["hits"]["hits"]
    result = {}
    excluded = {d["cik"] for d in already.values()}
    folder = HOME / "exhibits"
    folder.mkdir(parents=True, exist_ok=True)
    for h in sorted(hits, key=lambda h: h["_source"]["file_date"], reverse=True):
        row = h["_source"]
        form = row.get("file_type", "")
        if not re.match(r"^EX-(?:10|2|4)(?:[.-]|$)", form):
            continue
        cik = str(int(row["ciks"][0]))
        if cik in excluded:
            continue
        acc, _, name = h["_id"].partition(":")
        if not re.fullmatch(r"\d{10}-\d\d-\d{6}", acc) or not re.fullmatch(
            r"[\w.-]+\.html?", name, re.I
        ):
            continue
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{name}"
        p = folder / key(url)
        if not p.exists():
            try:
                p.write_text(feed.clean(feed.get(url).text))
            except Exception:
                continue
        text = p.read_text()
        if len(text) < 600:
            continue
        entity = row["display_names"][0]
        ticker = re.search(r"\(([A-Z]{1,6})(?:,|\))", entity)
        label = ticker[1] if ticker else entity.split(" (")[0].strip()[:29]
        if label in result or label in already:
            continue
        result[label] = dict(
            form=form, date=row["file_date"], kind="8-K exhibit", url=url, cik=cik, text=text
        )
        excluded.add(cik)
        if len(result) >= limit:
            break
    return result


def related(d):
    cik = d["cik"]
    directory = HOME / "linked"
    directory.mkdir(parents=True, exist_ok=True)
    index = directory / (cik + ".json")
    if not index.exists() or time.time() - index.stat().st_mtime > 21600:
        data = feed.get("https://data.sec.gov/submissions/CIK" + cik.zfill(10) + ".json").json()[
            "filings"
        ]["recent"]
        index.write_text(json.dumps(data))
    data = json.loads(index.read_text())
    candidates = []
    forms = {
        "Merger": ["8-K", "PREM14A", "DEFM14A"],
        "Rights": ["424B5", "424B3", "8-K", "N-2/A", "497"],
        "Fund tender": ["SC TO-I", "SC TO-I/A"],
    }.get(d["kind"], ["8-K", "10-12B/A"])
    for day, form, acc, name in zip(
        *(data[k] for k in ["filingDate", "form", "accessionNumber", "primaryDocument"])
    ):
        if (
            form not in forms
            or not re.fullmatch(r"[\w.-]+\.html?", name, re.I)
            or not re.fullmatch(r"\d{10}-\d\d-\d{6}", acc)
        ):
            continue
        delta = (date.fromisoformat(day) - date.fromisoformat(d["date"])).days
        if not -120 <= delta <= 90:
            continue
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{name}"
        if url == d["url"]:
            continue
        candidates.append((abs(delta), dict(form=form, url=url, date=day)))
    for _, doc in sorted(candidates, key=lambda v: v[0])[:7]:
        p = directory / key(doc["url"])
        if not p.exists():
            try:
                raw = feed.get(doc["url"]).text
                text = feed.clean(raw)
                links = re.findall(r'(?i)href="(?:\./)?([\w.-]*(?:ex2[-_.]?1|ex99a1i)\.html?)"', raw)
                p.write_text(json.dumps([text, list(dict.fromkeys(links))[:1]]))
            except Exception:
                continue
        txt, links = json.loads(p.read_text())
        yield dict(doc, text=txt)
        for name in links:
            u = doc["url"].rsplit("/", 1)[0] + "/" + name
            cp = directory / key(u)
            if not cp.exists():
                try:
                    cp.write_text(feed.clean(feed.get(u).text))
                except Exception:
                    continue
            yield dict(doc, url=u, form="Exhibit", text=cp.read_text())


def compare(d, case, others):
    # These are review leads. A repeated sentence does not validate an entire deal.
    links = []
    for o in others:
        later = o["date"] > d["date"]
        shared = next(
            (
                excerpt(o, re.escape(c["quote"][-165:]))
                for c in case["evidence"]
                if len(c["quote"]) >= 165 and c["quote"][-165:] in o["text"]
            ),
            None,
        )
        if shared:
            links.append(dict(shared, role="Repeated wording"))
        if later and d["kind"] == "Rights":
            hit = excerpt(
                o,
                r"the final subscription price is \$[\d.]+ per share|subscription rights at the subscription price of \$\d+\.\d+ per whole share|subscription rights to purchase an aggregate of [\d,]+ shares.{0,80}subscription price of \$[\d.]+",
                0,
                135,
            )
            if hit:
                links.append(dict(hit, role="Later outcome · excluded from input"))
        if o["form"].endswith("/A") or later:
            change = excerpt(
                o,
                r"(?:amend\w*|modif\w*|extend\w*|terminat\w*|chang\w*) [^.]{0,90}(?:subscription price|exchange ratio|expiration date|merger consideration|offer price)[^.]{0,110}",
                55,
                75,
            )
            if change:
                links.append(dict(change, role="Possible change · reconcile manually"))
    return links[:6]


def report(docs, linker=None):
    counts = Counter(w for d in docs.values() for w in terms(d["text"][:2000000]))
    checks = []
    leads = []
    errors = []
    nlinked = 0
    for ticker, d in docs.items():
        info = dict(symbol=ticker, date=d["date"], form=d["form"], url=d["url"], kind=d["kind"])
        other = []
        cases = grounded([d])
        ev = mine([d], counts)
        if linker and (
            cases
            or d["form"].endswith("/A")
            or re.search(r"(?i)amends and supplements|amended and restated agreement", d["text"][:6000])
        ):
            try:
                other = list(linker(d))
            except Exception as e:
                errors.append(ticker + " · " + type(e).__name__)
            nlinked += len(other)
        for case in cases:
            checks.append(dict(info, **case, links=compare(d, case, other)))
        if ev:
            leads.append(dict(info, evidence=ev, links=compare(d, dict(evidence=ev), other)))
        # Two documents with shared distinctive terms may be worth reasoning over together.
        for o in other:
            if o["date"] >= d["date"] or not ev:
                continue
            shared = terms(ev[0]["quote"]) & terms(o["text"][:250000])
            if len([w for w in shared if counts[w] <= len(docs) * 0.5]) < 2:
                continue
            combo = mine([d, o], counts)
            if len({e["url"] for e in combo}) == 2:
                leads.append(dict(info, evidence=combo, links=[], pair=True))
                break
    return dict(
        at=datetime.now(UTC).isoformat(),
        documents=len(docs),
        linked=nlinked,
        errors=errors,
        cases=checks,
        leads=leads,
    )


def infer(ev):
    req = json.dumps(dict(id="probe", prompt=prompt(ev))) + "\n"
    out = subprocess.run(
        [NODE, str(ROOT / "local/propose.mjs")],
        input=req,
        text=True,
        capture_output=True,
        timeout=195,
        check=True,
        env={"CONTRACT_MODEL": MODEL, "PATH": os.getenv("PATH", "/usr/bin:/bin"), "HOME": str(HOME)},
    )
    msg = json.loads(out.stdout.strip().splitlines()[-1])
    return validate(msg["answer"], ev)


def ready():
    return bool(NODE and MODEL and Path(MODEL).is_file())


def atomic(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False))
    tmp.replace(path)


lock = threading.RLock()
inference_lock = threading.Lock()
jobs = {}
busy = False
problem = ""


def current():
    path = HOME / "scan.json"
    data = json.loads((path if path.exists() else ROOT / "contract_examples.json").read_text())
    return dict(data, busy=busy, problem=problem, model=ready())


def adversary(case, proposal):
    """Search just below/above every numeric breakpoint as well as on a regular grid."""
    if proposal.get("rejected"):
        return proposal
    f, nums = compile_rule(case["formula"])
    try:
        g, more = compile_rule(proposal["formula"])
        step = Fraction(1, 100)
        xs = {Fraction(str(case["x"])), Fraction(1), Fraction(2)}
        for n in nums | more:
            if 0 < n <= 1000000:
                xs.update([n - step, n, n + step])
        if case.get("domain") == "binary":
            xs = {Fraction(0), Fraction(1)}
        if case.get("domain") == "fraction":
            xs = {Fraction(i, 100) for i in range(1, 101)}
        count = 0
        for x in sorted(xs, reverse=True):
            if x <= 0 and case.get("domain") != "binary":
                continue
            for q in (1, 2, 3, 4, 5, 10, 99, 100):
                want = f(q, x)
                got = g(q, x)
                if want != got:
                    return dict(
                        rejected=f"At q = {q}, x = {float(x):g}, the model yields {float(got):,.5f} and the clause check yields {float(want):,.5f}.",
                        formulaTried=proposal["formula"],
                    )
                count += 1
        return dict(proposal, comparisons=count)
    except (ValueError, ArithmeticError):
        return dict(
            rejected="Undefined on at least one branch of the clause check.",
            formulaTried=proposal["formula"],
        )


def enrich(data, limit=4):
    if not ready():
        return
    folder = HOME / "inferences"
    folder.mkdir(exist_ok=True, parents=True)
    # Alternate open-ended hypotheses and independent attempts at controlled cases.
    from itertools import zip_longest

    candidates = sorted(data["leads"], key=lambda c: not c.get("pair"))
    new = [c for c in candidates if c["kind"] == "8-K exhibit"]
    if new:
        candidates.remove(new[0])
        candidates.insert(1, new[0])
    for pair in zip_longest(candidates, data["cases"]):
        for index, lead in enumerate(pair):
            if lead is None:
                continue
            p = folder / key(prompt(lead["evidence"]) + "|" + Path(MODEL).name)
            if not p.exists():
                if limit <= 0:
                    continue
                with inference_lock:
                    answer = infer(lead["evidence"])
                    atomic(p, answer)
                limit -= 1
            proposal = json.loads(p.read_text())
            if index:
                lead["audit"] = adversary(lead, proposal)
            else:
                lead["model"] = proposal
            atomic(HOME / "scan.json", data)


def refresh(rows):
    global busy, problem
    try:
        HOME.mkdir(exist_ok=True, parents=True)
        docs = primary(rows, HOME.parent / "sec")
        if not docs:
            raise ValueError("No cached filings")
        warnings = []
        try:
            docs.update(exhibits(docs))
        except Exception as e:
            warnings.append("Exhibit search · " + type(e).__name__)
        data = report(docs, related)
        data["errors"].extend(warnings)
        if not data["cases"] and not data["leads"]:
            raise ValueError("No passages")
        atomic(HOME / "scan.json", data)
        enrich(data)
    except Exception as e:
        problem = "Contract scan interrupted · " + type(e).__name__
    finally:
        busy = False


def launch(rows):
    global busy, problem
    with lock:
        if busy:
            return
        busy = True
        problem = ""
        threading.Thread(target=refresh, args=(rows,), daemon=True).start()


def analyze(docs, model):
    data = [
        dict(text=" ".join(s.split()), form=f"Input {i + 1}", url="", date="")
        for i, s in enumerate(docs)
    ]
    cases = grounded(data)
    if len(data) > 1:
        for c in cases:
            c["test"] = (
                "Check for conflicting clauses and amendment priority across inputs. " + c["test"]
            )
    ev = mine(data)
    if sum(len(d["text"]) for d in data) <= 3500:
        ev = [window(d, 0, len(d["text"])) for d in data]
    if not ev:
        raise ValueError("Include at least one numerical contract clause.")
    result = dict(cases=cases, evidence=ev)
    if model:
        if not ready():
            raise ValueError("The local model is offline.")
        with lock:
            if any(x["state"] == "running" for x in jobs.values()):
                raise ValueError("A private proposal is already running.")
            if len(jobs) > 10:
                jobs.clear()
            k = os.urandom(16).hex()
            result["job"] = k
            jobs[k] = dict(state="running")

        def run():
            try:
                with inference_lock:
                    answer = infer(ev)
                if len(cases) == 1:
                    answer = adversary(cases[0], answer)
                jobs[k] = dict(state="done", model=answer)
            except Exception as e:
                jobs[k] = dict(state="failed", model=dict(rejected=type(e).__name__))

        threading.Thread(target=run, daemon=True).start()
    return result
