#!/usr/bin/env python3
"""Create and seal the next DLT prediction in Supabase for existing ledger users.

The generator mirrors FINAL 1.5's deterministic uniform-probability portfolio
algorithm (FINAL11 seed namespace). It never replaces an existing issue.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TABLE = "dlt_prediction_records"
TZ = ZoneInfo("Asia/Shanghai")
WINDOW = 120
COUNT = 3


def now():
    return datetime.now(TZ).isoformat()


def fnv1a(text):
    value = 2166136261
    for char in text:
        value ^= ord(char)
        value = (value * 16777619) & 0xFFFFFFFF
    return value


def mulberry32(seed):
    state = seed & 0xFFFFFFFF
    def random():
        nonlocal state
        state = (state + 0x6D2B79F5) & 0xFFFFFFFF
        t = state
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0
    return random


def choose_weighted(scores, count, rng):
    pool = [{"n": i + 1, "w": max(0.0000001, score)}
            for i, score in enumerate(scores)]
    chosen = []
    while len(chosen) < count:
        total = sum(item["w"] for item in pool)
        target = rng() * total
        index = len(pool) - 1
        for i, item in enumerate(pool):
            target -= item["w"]
            if target <= 0:
                index = i
                break
        chosen.append(pool.pop(index)["n"])
    return sorted(chosen)


def pick(seed):
    rng = mulberry32(seed)
    return {
        "front": choose_weighted([1.0] * 35, 5, rng),
        "back": choose_weighted([1.0] * 12, 2, rng),
    }


def overlap(left, right):
    return len(set(left) & set(right))


def make_portfolio(issue):
    seed = f"{issue}|uniform|{WINDOW}|FINAL11|portfolio"
    lines, used_front, used_back = [], set(), set()
    for line in range(COUNT):
        best, best_score = None, float("-inf")
        for candidate in range(1200):
            proposal = pick(fnv1a(
                f"{seed}|line{line}|candidate{candidate}"))
            if any(old["front"] == proposal["front"]
                   and old["back"] == proposal["back"] for old in lines):
                continue
            new_front = sum(n not in used_front for n in proposal["front"])
            new_back = sum(n not in used_back for n in proposal["back"])
            pair_penalty = sum(
                overlap(proposal["front"], old["front"]) * 1.5
                + overlap(proposal["back"], old["back"]) * 2.5
                for old in lines
            )
            tie = mulberry32(fnv1a(
                f"{seed}|tie{line}|{candidate}"))()
            score = new_front * 2.2 + new_back * 3.2 - pair_penalty + tie * 0.0001
            if score > best_score:
                best_score, best = score, proposal
        if best is None:
            raise RuntimeError("Could not generate complete prediction portfolio")
        lines.append(best)
        used_front.update(best["front"])
        used_back.update(best["back"])
    return lines


def request_json(url, headers, method="GET", payload=None):
    data = None if payload is None else json.dumps(
        payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"Supabase HTTP {exc.code}: {detail}") from exc


def next_issue(latest):
    year, sequence = int(latest[:2]), int(latest[2:])
    sequence += 1
    if sequence > 200:
        year += 1
        sequence = 1
    if year > 99:
        raise RuntimeError("Issue year overflow")
    return f"{year:02d}{sequence:03d}"


def load_history():
    data = json.loads((ROOT / "history.json").read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise RuntimeError("history.json must contain an array")
    by_issue = {}
    for row in data:
        issue = str(row.get("issue", ""))
        front, back = row.get("front"), row.get("back")
        if (len(issue) != 5 or not issue.isdigit()
                or not isinstance(front, list) or len(front) != 5
                or not isinstance(back, list) or len(back) != 2
                or len(set(front)) != 5 or len(set(back)) != 2
                or any(type(n) is not int or not 1 <= n <= 35 for n in front)
                or any(type(n) is not int or not 1 <= n <= 12 for n in back)):
            continue
        by_issue[issue] = {
            "issue": issue, "date": str(row.get("date", "")),
            "front": sorted(front), "back": sorted(back),
            "source": row.get("source", "未注明"),
        }
    rows = [by_issue[key] for key in sorted(by_issue)]
    if len(rows) <= WINDOW:
        raise RuntimeError("Not enough valid history for 120-draw window")
    latest = rows[-1]
    if not latest["date"]:
        raise RuntimeError("Newest historical draw has no date; refusing auto-seal")
    draw_date = datetime.fromisoformat(latest["date"][:10]).date()
    today = datetime.now(TZ).date()
    if draw_date > today or (today - draw_date).days > 10:
        raise RuntimeError(
            f"Newest history is stale or future-dated: {latest['issue']} {latest['date']}")
    return rows, latest


def supabase_config():
    base = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    if not base.startswith("https://") or not key:
        raise RuntimeError("Missing or invalid Supabase service configuration")
    headers = {
        "apikey": key, "Authorization": f"Bearer {key}",
        "Content-Type": "application/json", "Accept": "application/json",
    }
    return base, headers


def fetch_ledger_users(base, headers):
    users, offset = set(), 0
    while True:
        query = urllib.parse.urlencode({
            "select": "user_id,issue", "limit": "1000", "offset": str(offset),
        })
        rows = request_json(f"{base}/rest/v1/{TABLE}?{query}", headers)
        if not isinstance(rows, list):
            raise RuntimeError("Unexpected Supabase ledger response")
        users.update(row["user_id"] for row in rows if row.get("user_id"))
        if len(rows) < 1000:
            return users
        offset += len(rows)


def issue_exists(base, headers, user_id, issue):
    query = urllib.parse.urlencode({
        "select": "issue", "user_id": f"eq.{user_id}",
        "issue": f"eq.{issue}", "limit": "1",
    })
    rows = request_json(f"{base}/rest/v1/{TABLE}?{query}", headers)
    if not isinstance(rows, list):
        raise RuntimeError("Could not check existing sealed issue")
    return bool(rows)


def seal(base, headers, user_id, issue, record):
    url = f"{base}/rest/v1/{TABLE}?on_conflict=user_id%2Cissue"
    request_json(url, {
        **headers, "Prefer": "resolution=ignore-duplicates,return=minimal",
    }, method="POST", payload={
        "user_id": user_id, "issue": issue, "record": record,
    })


def main():
    rows, latest = load_history()
    target = next_issue(latest["issue"])
    lines = make_portfolio(target)
    record = {
        "issue": target, "model": "uniform", "window": WINDOW,
        "front": lines[0]["front"], "back": lines[0]["back"],
        "lines": lines, "createdAt": now(),
        "historyCutoff": latest["issue"], "historySource": latest["source"],
        "version": "FINAL-2.0-AUTO", "autoGenerated": True, "actual": None,
    }
    base, headers = supabase_config()
    users = fetch_ledger_users(base, headers)
    if not users:
        raise RuntimeError("No existing cloud ledger user; refusing to guess account")
    sealed, skipped = 0, 0
    for user_id in sorted(users):
        if issue_exists(base, headers, user_id, target):
            skipped += 1
            continue
        seal(base, headers, user_id, target, record)
        sealed += 1
    print(
        f"Auto prediction complete: target={target}, history_cutoff={latest['issue']}, "
        f"valid_history={len(rows)}, tickets={len(lines)}, users={len(users)}, "
        f"newly_sealed={sealed}, already_exists={skipped}, version=FINAL-2.0-AUTO"
    )


if __name__ == "__main__":
    main()
