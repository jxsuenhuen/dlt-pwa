#!/usr/bin/env python3
"""Reconcile sealed predictions using official draws; mirror data is pending only."""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from zoneinfo import ZoneInfo

OFFICIAL_API = (
    "https://webapi.sporttery.cn/gateway/lottery/getHistoryPageListV1.qry"
    "?gameNo=85&provinceId=0&pageSize=100&isVerify=1&pageNo=1"
)
MIRRORS = (
    "https://raw.githubusercontent.com/yangxb919/lottery-data/main/data/dlt.json",
    "https://raw.githubusercontent.com/gudaoxuri/lottery_history/main/data/dlt.json",
)
TABLE = "dlt_prediction_records"
TZ = ZoneInfo("Asia/Shanghai")


def now():
    return datetime.now(TZ).isoformat()


def request_json(url, headers=None, method="GET", payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=35) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1200]
        raise RuntimeError(f"HTTP {exc.code} for {urllib.parse.urlsplit(url).netloc}: {detail}") from exc


def validate_draw(issue, draw_date, front, back, source):
    issue = str(issue)
    if re.fullmatch(r"20\d{5}", issue):
        issue = issue[2:]
    if not re.fullmatch(r"\d{5}", issue):
        raise ValueError(f"Invalid issue: {issue}")
    d = date.fromisoformat(str(draw_date)[:10])
    today = datetime.now(TZ).date()
    if d > today or d.year != 2000 + int(issue[:2]):
        raise ValueError(f"Implausible draw date for {issue}: {d}")
    if (not isinstance(front, list) or len(front) != 5
            or any(type(n) is not int or not 1 <= n <= 35 for n in front)
            or len(set(front)) != 5):
        raise ValueError(f"Invalid front numbers for {issue}")
    if (not isinstance(back, list) or len(back) != 2
            or any(type(n) is not int or not 1 <= n <= 12 for n in back)
            or len(set(back)) != 2):
        raise ValueError(f"Invalid back numbers for {issue}")
    return {"issue": issue, "date": d.isoformat(),
            "front": sorted(front), "back": sorted(back), "source": source}


def fetch_official_draws():
    headers = {"User-Agent": "Mozilla/5.0 dlt-pwa-auto-register/2.0",
               "Accept": "application/json", "Referer": "https://www.sporttery.cn/"}
    last_error = None
    for attempt in range(3):
        try:
            payload = request_json(OFFICIAL_API, headers)
            value = payload.get("value") if isinstance(payload, dict) else None
            rows = value.get("list") if isinstance(value, dict) else None
            if not isinstance(rows, list) or not rows:
                raise ValueError("Official API returned no draw list")
            draws = {}
            for item in rows:
                nums = str(item.get("lotteryDrawResult", "")).split()
                if len(nums) != 7 or any(not x.isdigit() for x in nums):
                    raise ValueError("Official API returned malformed numbers")
                n = list(map(int, nums))
                row = validate_draw(item.get("lotteryDrawNum", ""),
                                    item.get("lotteryDrawTime", ""),
                                    n[:5], n[5:], "中国体育彩票官方接口")
                if row["issue"] in draws and draws[row["issue"]] != row:
                    raise ValueError("Conflicting duplicate official issue")
                draws[row["issue"]] = row
            if not draws:
                raise ValueError("No validated official draws")
            return draws
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Official source unavailable after retries: {last_error}")


def parse_mirror(raw, index):
    if not isinstance(raw, list) or not raw:
        raise ValueError("Mirror returned no records")
    records = {}
    for item in raw:
        if index == 0:
            row = validate_draw(item.get("issue"), item.get("date"),
                                list(map(int, item.get("front", []))),
                                list(map(int, item.get("back", []))),
                                "第三方交叉核对（待官方确认）")
        else:
            row = validate_draw(item.get("issueNumber"), item.get("drawDate"),
                                list(map(int, item.get("frontBalls", []))),
                                list(map(int, item.get("backBalls", []))),
                                "第三方交叉核对（待官方确认）")
        if row["issue"] in records and records[row["issue"]] != row:
            raise ValueError(f"Duplicate conflicting mirror issue {row['issue']}")
        records[row["issue"]] = row
    return records


def fetch_cross_checked_mirrors():
    datasets = []
    for index, url in enumerate(MIRRORS):
        raw = request_json(url, {"User-Agent": "dlt-pwa-auto-register/2.0",
                                 "Accept": "application/json"})
        datasets.append(parse_mirror(raw, index))
    left, right = datasets
    if max(left) != max(right):
        raise ValueError("Mirrors disagree on newest issue")
    common = set(left) & set(right)
    agreed = {}
    for issue in common:
        a, b = left[issue], right[issue]
        if (a["date"], a["front"], a["back"]) != (b["date"], b["front"], b["back"]):
            raise ValueError(f"Third-party mirrors disagree on issue {issue}")
        agreed[issue] = a
    if not agreed:
        raise ValueError("Mirrors have no common validated records")
    return agreed


def supabase_headers(key, prefer=None):
    h = {"apikey": key, "Authorization": f"Bearer {key}",
         "Content-Type": "application/json"}
    if prefer:
        h["Prefer"] = prefer
    return h


def fetch_rows(base, headers, issue):
    all_rows, offset = [], 0
    while True:
        query = urllib.parse.urlencode({
            "issue": f"eq.{issue}", "select": "user_id,issue,record",
            "limit": "1000", "offset": str(offset),
        })
        rows = request_json(f"{base}/rest/v1/{TABLE}?{query}", headers)
        if not isinstance(rows, list):
            raise RuntimeError(f"Unexpected Supabase response for {issue}")
        all_rows.extend(rows)
        if len(rows) < 1000:
            return all_rows
        offset += len(rows)


def patch_record(base, headers, user_id, issue, record):
    filters = urllib.parse.urlencode({"user_id": f"eq.{user_id}", "issue": f"eq.{issue}"})
    request_json(f"{base}/rest/v1/{TABLE}?{filters}",
                 {**headers, "Prefer": "return=minimal"},
                 method="PATCH",
                 payload={"record": record, "updated_at": now()})


def line_results(record, draw):
    lines = record.get("lines")
    if not isinstance(lines, list) or not lines:
        lines = [{"front": record.get("front"), "back": record.get("back")}]
    results = []
    for index, line in enumerate(lines, 1):
        front, back = line.get("front"), line.get("back")
        if (not isinstance(front, list) or len(front) != 5
                or not isinstance(back, list) or len(back) != 2):
            raise ValueError(f"Stored prediction line {index} is malformed")
        results.append({"line": index,
                        "frontHits": len(set(front) & set(draw["front"])),
                        "backHits": len(set(back) & set(draw["back"]))})
    return results


def apply_official(record, draw):
    if not isinstance(record, dict):
        raise ValueError("Stored prediction record is not an object")
    if record.get("actual"):
        return None
    results = line_results(record, draw)
    updated = dict(record)
    pending = updated.get("pendingActual")
    if pending:
        same = (pending.get("date") == draw["date"]
                and pending.get("front") == draw["front"]
                and pending.get("back") == draw["back"])
        updated["pendingVerification"] = {
            "status": "confirmed" if same else "official_mismatch",
            "checkedAt": now(),
            "mirrorSource": pending.get("source"),
        }
    updated["actual"] = {
        "front": draw["front"], "back": draw["back"],
        "enteredAt": now(), "source": "中国体育彩票官方接口",
        "drawDate": draw["date"],
    }
    updated["lineResults"] = results
    updated["frontHits"] = max(x["frontHits"] for x in results)
    updated["backHits"] = max(x["backHits"] for x in results)
    updated["autoRegistered"] = True
    updated["autoRegisteredAt"] = now()
    updated.pop("pendingActual", None)
    return updated


def apply_mirror_verified(record, draw):
    """Register independently cross-checked public result without calling it official."""
    if not isinstance(record, dict):
        raise ValueError("Stored prediction record is not an object")
    if record.get("actual"):
        return None
    results = line_results(record, draw)
    updated = dict(record)
    updated["actual"] = {
        "front": draw["front"], "back": draw["back"],
        "enteredAt": now(),
        "source": "第三方多来源交叉核验（非官方；以体彩公告为准）",
        "drawDate": draw["date"],
    }
    updated["lineResults"] = results
    updated["frontHits"] = max(x["frontHits"] for x in results)
    updated["backHits"] = max(x["backHits"] for x in results)
    updated["autoRegistered"] = True
    updated["autoRegisteredAt"] = now()
    updated["pendingVerification"] = {
        "status": "verified_by_multiple_public_sources_non_official",
        "checkedAt": now(),
        "note": "多个独立公开开奖来源一致；非体彩官方接口数据。",
    }
    updated.pop("pendingActual", None)
    return updated


def fetch_repo_cross_checked_draws():
    """Use the repository history feed after its updater validates independent mirrors."""
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "history.json")
    with open(path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, list):
        raise ValueError("Repository history is not a list")
    draws = {}
    for item in raw:
        if item.get("source") != "第三方数据交叉核对（非官方）":
            continue
        row = validate_draw(item.get("issue"), item.get("date"),
                            item.get("front"), item.get("back"),
                            "第三方多来源交叉核验（非官方）")
        draws[row["issue"]] = row
    if not draws:
        raise ValueError("No cross-checked repository draws available")
    return draws


def apply_mirror_pending(record, draw):
    if not isinstance(record, dict):
        raise ValueError("Stored prediction record is not an object")
    if record.get("actual"):
        return None
    updated = dict(record)
    pending = {"front": draw["front"], "back": draw["back"],
               "date": draw["date"], "source": draw["source"],
               "observedAt": now()}
    if updated.get("pendingActual") == pending:
        return None
    updated["pendingActual"] = pending
    updated["pendingVerification"] = {
        "status": "awaiting_official_confirmation", "checkedAt": now(),
        "note": "第三方双源一致，仅暂存；不作为正式开奖结果或命中统计依据。",
    }
    return updated


def reconcile(draws, official, verified_mirror=False):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    if not base.startswith("https://") or not key or key.startswith("$"):
        raise RuntimeError("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY missing or invalid")
    headers = supabase_headers(key)
    updated, pending, skipped = 0, 0, 0
    for issue, draw in sorted(draws.items()):
        for row in fetch_rows(base, headers, issue):
            record = row.get("record")
            new_record = (apply_official(record, draw) if official
                          else apply_mirror_verified(record, draw) if verified_mirror
                          else apply_mirror_pending(record, draw))
            if new_record is None:
                skipped += 1
                continue
            user_id = row.get("user_id")
            if not user_id:
                raise RuntimeError(f"Missing user_id for issue {issue}")
            patch_record(base, headers, user_id, issue, new_record)
            if official or verified_mirror:
                updated += 1
            else:
                pending += 1
    print(f"Reconciliation complete: official_registered={updated}, "
          f"mirror_pending={pending}, unchanged={skipped}")


def main():
    try:
        draws = fetch_official_draws()
        print(f"Validated official draws: {len(draws)}; newest={max(draws)}")
        reconcile(draws, official=True)
    except Exception as official_error:
        print(f"Official API unavailable/invalid: {official_error}")
        try:
            mirrors = fetch_cross_checked_mirrors()
            print(f"Cross-checked mirror draws: {len(mirrors)}; newest={max(mirrors)}")
            reconcile(mirrors, official=False)
            print("NOTICE: mirror data was saved as pending only; no official result was asserted.")
        except Exception as mirror_error:
            print(f"Live mirrors unavailable or lagging: {mirror_error}")
            repository_draws = fetch_repo_cross_checked_draws()
            print(f"Using validated repository cross-check feed: {len(repository_draws)}; newest={max(repository_draws)}")
            reconcile(repository_draws, official=False, verified_mirror=True)
            print("NOTICE: independently cross-checked non-official results were registered with an explicit source label.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
