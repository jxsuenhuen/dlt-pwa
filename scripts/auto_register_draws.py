#!/usr/bin/env python3
"""Server-side official draw reconciliation for every user's sealed predictions.

Requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in the CI secret store.
Only the official Sporttery API is accepted; there is deliberately no mirror fallback.
"""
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
TABLE = "dlt_prediction_records"


def request_json(url, headers=None, method="GET", payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=35) as response:
        body = response.read().decode("utf-8")
        return json.loads(body) if body else None


def fetch_official_draws():
    headers = {
        "User-Agent": "Mozilla/5.0 dlt-pwa-official-reconciler/1.0",
        "Accept": "application/json",
        "Referer": "https://www.sporttery.cn/",
    }
    last_error = None
    for attempt in range(3):
        try:
            payload = request_json(OFFICIAL_API, headers)
            value = payload.get("value") if isinstance(payload, dict) else None
            rows = value.get("list") if isinstance(value, dict) else None
            if not isinstance(rows, list) or not rows:
                raise ValueError("Official API returned an empty or unexpected result")
            today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
            draws = {}
            for item in rows:
                raw_issue = str(item.get("lotteryDrawNum", ""))
                issue = raw_issue[2:] if re.fullmatch(r"20\d{5}", raw_issue) else raw_issue
                if not re.fullmatch(r"\d{5}", issue):
                    raise ValueError("Official API returned an invalid issue")
                raw_date = str(item.get("lotteryDrawTime", ""))
                if not re.match(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])", raw_date):
                    raise ValueError(f"Invalid official date for issue {issue}")
                draw_date = date.fromisoformat(raw_date[:10])
                if draw_date > today or draw_date.year != 2000 + int(issue[:2]):
                    raise ValueError(f"Implausible official date for issue {issue}")
                tokens = str(item.get("lotteryDrawResult", "")).split()
                if len(tokens) != 7 or any(not t.isdigit() for t in tokens):
                    raise ValueError(f"Invalid official numbers for issue {issue}")
                nums = [int(t) for t in tokens]
                front, back = nums[:5], nums[5:]
                if (len(set(front)) != 5 or len(set(back)) != 2
                        or any(n < 1 or n > 35 for n in front)
                        or any(n < 1 or n > 12 for n in back)):
                    raise ValueError(f"Out-of-range official numbers for issue {issue}")
                draw = {
                    "issue": issue, "date": draw_date.isoformat(),
                    "front": sorted(front), "back": sorted(back),
                    "source": "中国体彩接口",
                }
                if issue in draws and draws[issue] != draw:
                    raise ValueError(f"Duplicate conflicting official issue {issue}")
                draws[issue] = draw
            if not draws:
                raise ValueError("No validated official draws")
            return draws
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Official source unavailable after retries: {last_error}")


def hits(predicted, actual):
    return len(set(predicted) & set(actual))


def reconcile_record(record, draw):
    if not isinstance(record, dict):
        raise ValueError("Stored prediction record is not an object")
    if record.get("actual"):
        return None
    lines = record.get("lines")
    if not isinstance(lines, list) or not lines:
        lines = [{"front": record.get("front"), "back": record.get("back")}]
    results = []
    for index, line in enumerate(lines, 1):
        front, back = line.get("front"), line.get("back")
        if (not isinstance(front, list) or len(front) != 5
                or not isinstance(back, list) or len(back) != 2):
            raise ValueError(f"Stored prediction line {index} is malformed")
        results.append({
            "line": index,
            "frontHits": hits(front, draw["front"]),
            "backHits": hits(back, draw["back"]),
        })
    updated = dict(record)
    updated["actual"] = {
        "front": draw["front"], "back": draw["back"],
        "enteredAt": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "source": "中国体育彩票官方接口",
        "drawDate": draw["date"],
    }
    updated["lineResults"] = results
    updated["frontHits"] = max(x["frontHits"] for x in results)
    updated["backHits"] = max(x["backHits"] for x in results)
    updated["autoRegistered"] = True
    updated["autoRegisteredAt"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    return updated


def supabase_headers(service_key, prefer=None):
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    return headers


def reconcile_supabase(draws):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    service_key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    if not base.startswith("https://") or not service_key:
        raise RuntimeError("Supabase URL or service role key is missing")
    headers = supabase_headers(service_key)
    updated_count = 0
    skipped_count = 0
    for issue, draw in sorted(draws.items()):
        query = urllib.parse.urlencode({
            "issue": f"eq.{issue}",
            "select": "user_id,issue,record",
            "limit": "1000",
        })
        url = f"{base}/rest/v1/{TABLE}?{query}"
        rows = request_json(url, headers)
        if not isinstance(rows, list):
            raise RuntimeError(f"Unexpected Supabase response for {issue}")
        for row in rows:
            record = row.get("record")
            updated = reconcile_record(record, draw)
            if updated is None:
                skipped_count += 1
                continue
            user_id = row.get("user_id")
            if not user_id:
                raise RuntimeError(f"Missing owner for sealed issue {issue}")
            filters = urllib.parse.urlencode({
                "user_id": f"eq.{user_id}",
                "issue": f"eq.{issue}",
            })
            patch_url = f"{base}/rest/v1/{TABLE}?{filters}"
            request_json(
                patch_url,
                {**headers, "Prefer": "return=minimal"},
                method="PATCH",
                payload={"record": updated, "updated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()},
            )
            updated_count += 1
            print(f"Registered official draw issue={issue} for one sealed user record")
    print(f"Reconciliation complete: updated={updated_count}, already_registered={skipped_count}")
    return updated_count


def main():
    draws = fetch_official_draws()
    print(f"Validated {len(draws)} official draw records; newest issue={max(draws)}")
    updated = reconcile_supabase(draws)
    print(f"SUCCESS: {updated} sealed prediction records updated from official source")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
