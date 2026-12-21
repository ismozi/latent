"""Editable buyer hypotheses. Dollar amounts are proposed pilot prices, never sales."""

import re

# title, buyer, USD trial price, search terms, use, real-world validation
MARKETS = [
    (
        "Touchscreen audits",
        "Museum installations",
        1200,
        "touchscreen interaction installation usability museum kiosk",
        "Compare consenting testers’ attempted taps to app logs and locate areas where touches go missing.",
        "Record a calibrated test with deliberate dropped taps. Check each flag against a human review before quoting an audit.",
    ),
    (
        "Synth diagnostics",
        "Vintage audio repair",
        600,
        "synthesizer vintage voice chip instruments repair",
        "Screen faulty keyboards before a purchase or a repair estimate. A key contact and a voice chip have different repair costs.",
        "Collect known-good and bench-diagnosed instruments in rotating mode. Compare triage calls with a technician’s findings.",
    ),
    (
        "Pattern digitization",
        "Textile studios",
        450,
        "embroidery textile pattern apparel quilting digitization",
        "Use a maker’s authorized recording to identify repeated motifs worth converting into editable patterns.",
        "Compare tracked paths to stitch files for ten original designs. Measure deviation in millimeters and operator correction time.",
    ),
    (
        "Print diagnostics",
        "Managed print services",
        350,
        "printer laser drum office maintenance",
        "Identify likely causes of repeat defects before shipping parts or dispatching a repair team.",
        "Get calibrated pages and component pitches for one printer family. Check predictions against components actually replaced.",
    ),
    (
        "Freight invoice checks",
        "Shipping & logistics",
        700,
        "shipping freight parcel dimensions logistics",
        "Flag parcels where the apparent width could change a carrier fee bracket.",
        "Get consent to compare measured widths, calibrated photos and invoices for a single merchant. Track recovered dollars.",
    ),
    (
        "Acoustic surveys",
        "Venue engineering",
        550,
        "acoustic room sound engineering venue",
        "Estimate reflective surface distances to target a room survey.",
        "Compare repeated acoustic tests to a laser distance meter across rooms with furniture, music and multiple echoes.",
    ),
    (
        "Motion restoration",
        "Animation studios",
        500,
        "animation motion curve restoration studio",
        "Classify easing in approved renders when a studio loses its original animation project.",
        "Ask an animator to export reference curves. Compare reconstructed timing and quantify hours saved.",
    ),
    (
        "Motor inspections",
        "Industrial maintenance",
        850,
        "industrial motor vibration machinery maintenance",
        "Screen rotation speed changes from a recording before scheduling an on-site inspection.",
        "Measure motor speed simultaneously with a tachometer under multiple loads and microphone distances.",
    ),
    (
        "Lighting cue recovery",
        "Live production",
        750,
        "lighting concert events stage programming",
        "Recover a likely lighting tempo from authorized show footage to inform a cue sheet.",
        "Compare footage at multiple frame rates with the operator’s cue log. Test aliasing and camera exposure changes.",
    ),
]


def catalog():
    keys = ["title", "buyer", "price", "keywords", "use", "validate"]
    return [dict(id=str(i), **dict(zip(keys, row))) for i, row in enumerate(MARKETS)]


def tokens(s):
    return set(re.findall(r"[a-z0-9]{3,}", s.lower())) - {"and", "the", "for", "from", "with"}


def matches(runs, markets):
    """Retrieve a buyer by term overlap, then rank supporting runs by conservative lift."""
    result = []
    for market in markets:
        terms = tokens(market["keywords"])
        candidates = []
        for run in runs:
            if not run.get("qualified"):
                continue
            query = tokens(run["task"]["tags"] + " " + run["task"]["title"])
            overlap = terms & query
            if not overlap:
                continue
            strength = len(overlap) / len(terms)
            score = (run["lower"] - run["baseline"]) * strength
            candidates.append((score, run, sorted(overlap)))
        if candidates:
            score, run, common = max(candidates, key=lambda item: item[0])
            result.append(dict(**market, run=run["id"], terms=common, score=score))
    return sorted(result, key=lambda m: -m["score"])
