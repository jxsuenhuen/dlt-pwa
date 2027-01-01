"""Independent 2026 source audit and reference calculation. No model tuning or settlement."""
import csv
import hashlib
import json
from collections import Counter
from datetime import date, timedelta
from itertools import accumulate
from math import fsum, isclose
from pathlib import Path
from sys import argv
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
LAB = HERE.parent


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def dates_2026():
    for i in range(365):
        day = date(2026, 1, 1) + timedelta(days=i)
        if day.weekday() in (0, 2, 5) and not (
            date(2026, 2, 14) <= day <= date(2026, 2, 23)
            or date(2026, 10, 1) <= day <= date(2026, 10, 4)
        ):
            yield day.isoformat()


def check(history, sources):
    dates = list(dates_2026())
    items = [r for r in history if r["issue"].startswith("26")]
    records = {r["issue"]: r for r in items}
    require(len(sources) == len(dates) == len(records) == len(items) == 150, "Coverage")
    require(len({s["url"] for s in sources}) == 150, "Duplicate reference")
    hosts = Counter()
    gap = 0
    prior = []
    for i, (src, day) in enumerate(zip(sources, dates), 1):
        issue = str(26000 + i)
        require((src["issue"], src["date"]) == (issue, day), "Calendar " + issue)
        row = records[issue]
        url = urlparse(src["url"])
        host = (url.hostname or "").removeprefix("www.").removeprefix("api.")
        require(url.scheme == "https" and host in {"js-lottery.com", "gdlottery.cn", "cqtcw.net"},
                "Invalid source " + issue)
        hosts[host] += 1
        require(not row.get("date") or row["date"] == day, "Stored date " + issue)
        gap += not row.get("date") and not row.get("source")
        entry = [issue, day, sorted(row["front"]), sorted(row["back"])]
        expected = hashlib.sha256(json.dumps(entry, separators=(",", ":")).encode()).hexdigest()
        require(expected == src["draw_sha256"], "Draw mismatch " + issue)
        prior.append({"issue":issue, "front":entry[2], "back":entry[3]})
    lock = json.loads((LAB / "locks/27001.json").read_text())
    data = json.dumps(prior[-120:], sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(data).hexdigest() == lock["prior_sha256"], "27001 input")
    return {"verified_draws":len(items), "sources":dict(hosts), "missing_date_and_source":gap,
            "verified_27001_inputs":120}


def null_band(report):
    # The three entries for one draw are dependent. Convolve one DRAW at a time.
    n = next(iter(report["models"].values()))["draws"]
    require(all(m["draws"] == m["disjoint_draws"] == n and m["lines"] == 3*n
                for m in report["models"].values()), "Unequal or overlapping portfolios")
    theory = report["theory"]["three_disjoint"]
    counts = theory["counts_by_winning_lines"]
    require(counts == [17207127, 4149579, 69006, 0] and sum(counts)==theory["outcomes"],
            "Review theory before recalculating")
    p0, p1, p2 = (c/sum(counts) for c in counts[:3])
    dist = [1.0]
    for _ in range(n):
        new = [0.0]*(len(dist)+2)
        for k, mass in enumerate(dist):
            new[k] += p0*mass
            new[k+1] += p1*mass
            new[k+2] += p2*mass
        dist = new
    expected = 3*n*report["theory"]["one"]["any"]
    require(isclose(fsum(dist),1.0,abs_tol=1e-11,rel_tol=0) and
            isclose(fsum(i*m for i,m in enumerate(dist)),expected,rel_tol=1e-11),
            "Distribution check")
    cdf = list(accumulate(dist))
    interval = [next(i for i,c in enumerate(cdf) if c>=p) for p in (0.025,0.975)]
    return {"draws":n, "lines":3*n, "mean_winning_lines":round(expected,5),
            "central_95_winning_lines":interval,
            "prob_at_least_207_for_one_fixed_method":round(fsum(dist[207:]),6)}


if __name__ == "__main__":
    with (HERE/"sources-2026.csv").open(encoding="utf-8",newline="") as f:
        sources = list(csv.DictReader(f))
    rows = json.loads(Path(argv[1]).read_text())
    backtest = json.loads((LAB/"backtest.json").read_text())
    print(json.dumps({"source_audit":check(rows,sources),
                      "historical_null":null_band(backtest)},indent=2))
