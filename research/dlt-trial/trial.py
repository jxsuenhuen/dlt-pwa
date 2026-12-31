"""DLT FINAL 2.0 experiment v1. Python 3.11+, standard library, offline only."""
import argparse
import hashlib
import importlib.util
import json
import math
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from itertools import product
from pathlib import Path
from statistics import mean, stdev

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CST = timezone(timedelta(hours=8))
ENGINE = ROOT / "scripts/auto_generate_prediction.py"
EXPECTED = "41fb5b88e8ee21ebc6ea0a08af8370cca7d546a26b8bfb32230fc499d41b9197"
ZONES = {"front": (35, 5), "back": (12, 2)}
METHODS = ("final", "uniform_disjoint", "delay120", "freq120", "cold_hot30")
TIERS_2019 = ((0,0,9), (0,0,9), (0,9,8), (9,8,6), (7,5,4), (3,2,1))
TIERS_2026 = ((0,0,7), (0,0,7), (0,7,6), (7,6,5), (5,4,3), (3,2,1))


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_engine():
    # Pin the generator snapshot. Never run its main(), network or account functions.
    if hashlib.sha256(ENGINE.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError("Unreviewed reference generator")
    spec = importlib.util.spec_from_file_location("reference", ENGINE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REFERENCE = load_engine()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def check_ticket(line):
    for zone, (total, k) in ZONES.items():
        a = line[zone]
        require(isinstance(a, list) and len(a) == k and
                all(type(n) is int and 1 <= n <= total for n in a) and len(set(a)) == k,
                "Invalid " + zone)


def issue_ok(n):
    return isinstance(n, str) and re.fullmatch(r"[0-9]{5}", n) and 1 <= int(n[2:]) <= 160


def follows(prev, current):
    same = prev[:2] == current[:2]
    return (int(current) == int(prev)+1 if same else
            int(current[:2]) == int(prev[:2])+1 and current.endswith("001") and (prev == "07093" or int(prev[2:]) >= 130))


def history(path):
    rows = sorted(json.loads(Path(path).read_text()), key=lambda x: x["issue"])
    for i, row in enumerate(rows):
        require(issue_ok(row["issue"]), "Invalid issue")
        check_ticket(row)
        if i:
            require(follows(rows[i-1]["issue"], row["issue"]), "Duplicate or gap at "+row["issue"])
    return rows


def prize(issue, front, back):
    require(issue_ok(issue) and issue >= "19019", "No verified rules for this issue")
    require(0 <= front <= 5 and 0 <= back <= 2, "Invalid hit count")
    return (TIERS_2026 if issue >= "26014" else TIERS_2019)[front][back]


def score(lines, actual):
    check_ticket(actual)
    require(len(lines) == 3, "Exactly three entries required")
    grades = []
    for line in lines:
        check_ticket(line)
        hits = [len(set(line[z]).intersection(actual[z])) for z in ZONES]
        grades.append(prize(actual["issue"], *hits))
    return grades


def generate(prior, target):
    # The current outcome never enters this interface. Keep at most 120 prior draws.
    require(len(prior) == 120 and issue_ok(target) and follows(prior[-1]["issue"],target)
            and all(follows(a["issue"], b["issue"]) for a,b in zip(prior,prior[1:])), "Check cutoff")
    groups = {m: [{}, {}, {}] for m in METHODS[1:]}
    groups["final"] = REFERENCE.make_portfolio(target)
    for zone, (total, k) in ZONES.items():
        nums = list(range(1, total+1))
        # Stable pseudorandom order independent of outcomes, shared tie breaks.
        order = sorted(nums, key=lambda n: digest(["DLT1",target,zone,n]))
        freq = Counter(n for r in prior for n in r[zone])
        recent = Counter(n for r in prior[-30:] for n in r[zone])
        last = {n:i for i, r in enumerate(prior) for n in r[zone]}
        ranks = {
            "uniform_disjoint": order,
            "delay120": sorted(order, key=lambda n: last.get(n,-1)),
            "freq120": sorted(order, key=lambda n: freq[n], reverse=True),
            "cold_hot30": sorted(order, key=lambda n: recent[n], reverse=zone=="back")
        }
        for m, rank in ranks.items():
            for i in range(3):
                groups[m][i][zone] = sorted(rank[i*k:(i+1)*k])
    for lines in groups.values():
        for line in lines:
            check_ticket(line)
    return {m:groups[m] for m in METHODS}


def disjoint(lines):
    return all(len({x for row in lines for x in row[z]}) == k*len(lines)
               for z,(_,k) in ZONES.items())


def ways(total, k, n):
    for vector in product(range(k+1), repeat=n):
        if sum(vector) <= k:
            yield vector, math.comb(total-n*k,k-sum(vector))*math.prod(math.comb(k,h) for h in vector)


def exact(n):
    counts = [0]*(n+1)
    for f, nf in ways(35,5,n):
        for b, nb in ways(12,2,n):
            counts[sum(TIERS_2026[x][y] > 0 for x,y in zip(f,b))] += nf*nb
    total = math.comb(35,5)*math.comb(12,2)
    require(sum(counts) == total, "Outcome counting error")
    return {"counts_by_winning_lines":counts, "outcomes":total, "any":1-counts[0]/total}


def paired_delta(values):
    # Each element is one draw, not three independent observations.
    value = mean(values)
    se = stdev(values)/math.sqrt(len(values))
    return {"pp":round(100*value,4), "approx95_pp":[round(100*(value+s*1.96*se),4) for s in (-1,1)]}


def compare(grades, reference):
    a = [sum(g>0 for g in gs) for gs in grades]
    b = [sum(g>0 for g in gs) for gs in reference]
    plus = sum(x>0 and y==0 for x,y in zip(a,b))
    minus = sum(y>0 and x==0 for x,y in zip(a,b))
    n = plus + minus
    p = min(1, 2*sum(math.comb(n,i) for i in range(min(plus,minus)+1))/2**n)
    return {"line":paired_delta([(x-y)/3 for x,y in zip(a,b)]),
            "any":paired_delta([int(x>0)-int(y>0) for x,y in zip(a,b)]),
            "any_only_here":plus, "any_only_reference":minus, "mcnemar_two_sided":round(p,6)}


def summarize(grades):
    return {"winning_lines":sum(g>0 for row in grades for g in row),
            "lines":3*len(grades), "winning_draws":sum(any(row) for row in grades),
            "draws":len(grades)}


def replay_one(task):
    prior,target = task
    return generate(prior,target)


def benchmark(rows, n=1000, workers=1):
    require(len(rows)>=n+120 and n>=2, "Insufficient data")
    batch = rows[-n:]
    results = {m:[] for m in METHODS}
    full = Counter()
    fingerprints = []
    spurious = 0
    # Give workers strictly preceding draws and the target ID only.
    jobs = [(rows[i-120:i], rows[i]["issue"]) for i in range(len(rows)-n, len(rows))]
    if workers == 1:
        predictions = list(map(replay_one, jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            predictions = list(pool.map(replay_one, jobs, chunksize=5))
    for i, groups in enumerate(predictions, len(rows)-n):
        target = rows[i]["issue"]
        fingerprints.append([target,digest(groups)])
        for m, lines in groups.items():
            full[m] += disjoint(lines)
            results[m].append(score(lines,rows[i]))
        # Negative control only. This incorrect synthetic pair never enters the scores.
        maxima = [max(len(set(line[z]) & set(rows[i][z])) for line in groups["final"]) for z in ZONES]
        spurious += int(not any(results["final"][-1]) and bool(prize(target,*maxima)))
    models = {}
    for m, grades in results.items():
        model = summarize(grades)
        model["disjoint_draws"] = full[m]
        model["blocks"] = [summarize(grades[i:i+200]) for i in range(0,n,200)]
        model["prizes_by_rule"] = {key:dict(sorted(Counter(
            g for r,gs in zip(batch,grades) if (r["issue"]>="26014")==curr for g in gs if g).items()))
            for key,curr in (("2019",False),("2026",True))}
        for ref in ("final","uniform_disjoint"):
            if m != ref:
                model["vs_"+ref] = compare(grades,results[ref])
        models[m] = model
    line = exact(1)
    return {"version":1, "scope":"retrospective", "from":batch[0]["issue"], "to":batch[-1]["issue"],
            "rows_without_date":sum(not r.get("date") for r in batch),
            "rows_without_source":sum(not r.get("source") for r in batch),
            "input_sha256":digest(rows[-n-120:]), "predictions_sha256":digest(fingerprints),
            "theory":{"one":line,"three_disjoint":exact(3),"three_iid":1-(1-line["any"])**3},
            "misleading_maxima_if_read_as_win":spurious, "models":models}


def cutoff(day):
    return datetime.combine(day, time(21,0), tzinfo=CST)


def next_draw(prev):
    # Ministry of Finance notice 2026/30. Independently check any actual changes.
    day = prev + timedelta(days=1)
    while day.weekday() not in (0, 2, 5) or (
        date(2027,2,4) <= day <= date(2027,2,13) or
        date(2027,10,1) <= day <= date(2027,10,4)
    ):
        day += timedelta(days=1)
    return day


def window(rows):
    return [{"issue":r["issue"], **{z:sorted(r[z]) for z in ZONES}} for r in rows[-120:]]


def lock_record(rows, target, day, now):
    require(issue_ok(target) and day.strftime("%y")==target[:2] and day.weekday() in (0,2,5),
            "Check issue, year and draw day")
    require(now < cutoff(day), "No post-cutoff predictions")
    last = rows[-1]
    prev = date.fromisoformat(last["date"][:10])
    require(prev.strftime("%y")==last["issue"][:2] and prev < day and
            now >= datetime.combine(prev,time(21,25),tzinfo=CST), "Check previous draw")
    require(day == next_draw(prev), "Check calendar, missing draws or market closure")
    prior = window(rows)
    groups = generate(prior, target)
    return {"game":"DLT", "version":1, "issue":target, "draw_date":day.isoformat(),
            "locked_at":now.astimezone(CST).isoformat(timespec="seconds"),
            "history_cutoff":last["issue"], "prior_sha256":digest(prior),
            "program_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "reference_sha256":EXPECTED,
            "entry_sha256":{m:digest(lines) for m,lines in groups.items()}}


def verify(lock, rows):
    prior = [r for r in rows if r["issue"] < lock["issue"]]
    rebuilt = lock_record(prior, lock["issue"], date.fromisoformat(lock["draw_date"]),
                          datetime.fromisoformat(lock["locked_at"]))
    require(lock == rebuilt, "Record, program, prior draws or predictions changed")
    return generate(window(prior), lock["issue"])


def settle(lock, rows, official, url, now, commit, published):
    day = date.fromisoformat(lock["draw_date"])
    require(re.fullmatch("[0-9a-f]{40}", commit) and
            datetime.fromisoformat(lock["locked_at"]) <= published < cutoff(day),
            "Missing or late publication evidence")
    require(now >= datetime.combine(day,time(21,25),tzinfo=CST), "Draw not due")
    require(url.startswith("https://") and len(url)>12, "Supply the verified public result URL")
    check_ticket(official)
    actual = next((r for r in rows if r["issue"] == lock["issue"]), None)
    require(actual and actual["date"][:10] == lock["draw_date"] and
            all(sorted(actual[z])==sorted(official[z]) for z in ZONES), "Verified result mismatch")
    groups = verify(lock,rows)
    return {"issue":lock["issue"],"draw_date":lock["draw_date"],"source":url,
            "lock_commit":commit,"published_at":published.astimezone(CST).isoformat(),
            "lock_sha256":digest(lock),"checked_at":now.astimezone(CST).isoformat(timespec="seconds"),
            "actual":{k:actual[k] for k in ZONES},
            "grades":{m:score(lines,actual) for m,lines in groups.items()}}


def write_once(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as fd:
        fd.write(json.dumps(record, indent=2, ensure_ascii=False)+"\n")


def progress(rows):
    locks = {p.stem:p for p in (HERE/"locks").glob("*.json")}
    records = {p.stem:p for p in (HERE/"settled").glob("*.json")}
    require(records.keys() <= locks.keys(), "Unmatched result")
    grades = {m:[] for m in METHODS}
    for issue, path in sorted(records.items()):
        lock = json.loads(locks[issue].read_text())
        result = json.loads(path.read_text())
        rebuilt = settle(lock, rows, result["actual"], result["source"],
                         datetime.fromisoformat(result["checked_at"]), result["lock_commit"],
                         datetime.fromisoformat(result["published_at"]))
        require(issue==lock["issue"] and result == rebuilt, "Settlement changed")
        for m in METHODS:
            grades[m].append(result["grades"][m])
    return {"settled":len(records), "pending":sorted(locks.keys()-records.keys()),
            "models":{m:summarize(g) for m,g in grades.items()} if records else {}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--history", type=Path, default=ROOT/"history.json")
    actions = cli.add_subparsers(dest="action",required=True)
    replay = actions.add_parser("replay")
    replay.add_argument("--workers",type=int,default=1)
    actions.add_parser("progress")
    for op in ("lock","verify","settle"):
        sub = actions.add_parser(op)
        sub.add_argument("issue")
        if op=="lock":
            sub.add_argument("day",type=date.fromisoformat)
        if op=="settle":
            sub.add_argument("--source",required=True)
            sub.add_argument("--commit",required=True)
            sub.add_argument("--published",required=True,type=datetime.fromisoformat)
            for z,(_,k) in ZONES.items():
                sub.add_argument("--"+z,required=True,nargs=k,type=int)
    args = cli.parse_args()
    rows = history(args.history)
    if args.action == "progress":
        print(json.dumps(progress(rows),indent=2))
        return
    if args.action == "replay":
        fixed = [r for r in rows if r["issue"] <= "26150"]
        require(fixed[-1]["issue"]=="26150", "Missing end of fixed test")
        print(json.dumps(benchmark(fixed,workers=args.workers), indent=2))
        return
    require(issue_ok(args.issue), "Check issue ID")
    path = HERE/"locks"/(args.issue+".json")
    if args.action=="lock":
        data = lock_record(rows,args.issue,args.day,datetime.now(CST))
        require(datetime.now(CST) < cutoff(args.day), "Missed cutoff")
        write_once(path,data)
        print("Created",path)
        return
    lock = json.loads(path.read_text())
    require(lock["issue"]==args.issue,"Wrong lock")
    if args.action=="verify":
        print("Verified",args.issue,list(verify(lock,rows)))
    else:
        data = settle(lock,rows,{"front":args.front, "back":args.back},args.source,
                      datetime.now(CST),args.commit,args.published)
        path = HERE/"settled"/path.name
        write_once(path,data)
        print("Created",path)


if __name__=="__main__":
    main()
