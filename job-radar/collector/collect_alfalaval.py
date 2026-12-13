#!/usr/bin/env python3
"""Collect currently listed Suzhou/Kunshan order-related roles from Alfa Laval's official career site (diagnostic retry)."""
from role_filter import eligible
import hashlib
import html
import json
import os
import re
import sys
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE = "https://career.alfalaval.com"
SEARCH = BASE + "/jobs/search?country_codes%5B%5D=CN&page={page}"
SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
ANON_KEY = os.environ["SUPABASE_ANON_KEY"]
INGEST_SECRET = os.environ["JOB_RADAR_INGEST_SECRET"]
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SuzhouJobRadar/1.0 (+job discovery; official career pages only)"})
MATCH = re.compile(r"order|customer service|customer care|sales support|inside sales|customer operations|SAP|ERP|assistant|specialist|coordinator|订单|跟单|客户服务|销售支持|助理|专员", re.I)
CITY = re.compile(r"kunshan|suzhou|昆山|苏州", re.I)
COMPANY = "阿法拉伐（Alfa Laval）"
SOURCE = "Alfa Laval Careers（企业官方招聘）"


def soup_for(url):
    response = SESSION.get(url, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def jsonld_objects(soup):
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(tag.string or tag.get_text())
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                if "@graph" in item and isinstance(item["@graph"], list):
                    stack.extend(item["@graph"])
                yield item


def parse_detail(url, listing_title):
    soup = soup_for(url)
    text = soup.get_text(" ", strip=True)
    if not CITY.search(text):
        return None
    h1 = soup.find("h1")
    title = h1.get_text(" ", strip=True) if h1 else listing_title
    if not MATCH.search(title):
        return None
    job = next((x for x in jsonld_objects(soup) if x.get("@type") == "JobPosting"), {})
    description_html = job.get("description", "")
    description = BeautifulSoup(description_html, "html.parser").get_text(" ", strip=True) if description_html else text
    description = html.unescape(re.sub(r"\s+", " ", description))[:4500]
    location = "苏州·昆山" if re.search(r"kunshan|昆山", text, re.I) else "苏州"
    date_posted = job.get("datePosted")
    date_posted = date_posted[:10] if isinstance(date_posted, str) and re.match(r"^\d{4}-\d{2}-\d{2}", date_posted) else None
    apply_visible = bool(re.search(r"apply now|apply|现在申请|立即申请|申请职位", text, re.I))
    # A listing on the employer's live search page plus a reachable detail page and apply action is the verification basis.
    verified = apply_visible
    digest = hashlib.sha256(("alfalaval|" + title.lower() + "|" + url.lower()).encode()).hexdigest()
    category = "订单管理/处理" if MATCH.search(title) else "客户服务"
    return {
        "company": COMPANY, "title": title, "location": location, "salary": "",
        "category": category, "tags": ["外企", "企业官方招聘", "订单全流程", "苏州"],
        "description": description, "requirements": "",
        "published_at": date_posted, "source_url": url, "apply_url": url,
        "source_name": SOURCE, "status": "active" if verified else "unverified",
        "is_verified": verified, "content_hash": digest
    }


def main():
    found = {}
    successful_pages = 0
    total_links = 0
    for page in range(1, 6):
        url = SEARCH.format(page=page)
        try:
            soup = soup_for(url)
            successful_pages += 1
        except Exception as exc:
            print(f"Search page {page} unavailable: {exc}", file=sys.stderr)
            continue
        for a in soup.find_all("a", href=True):
            title = a.get_text(" ", strip=True)
            href = urljoin(BASE, a["href"])
            path = urlparse(href).path
            if "/jobs/" not in path or not MATCH.search(title):
                continue
            total_links += 1
            found[href] = title
        time.sleep(0.4)
    if successful_pages < 1 or total_links < 1:
        raise RuntimeError("Official career search returned no matching job links; refusing to close existing jobs.")
    accepted = []
    for url, title in found.items():
        try:
            job = parse_detail(url, title)
            if job and eligible(job['title'],job['description']):
                accepted.append(job)
                payload = requests.post(
                    SUPABASE_URL + "/functions/v1/ingest-job",
                    headers={"apikey": ANON_KEY, "Content-Type": "application/json", "x-job-radar-ingest-secret": INGEST_SECRET},
                    json=job, timeout=30
                )
                if not payload.ok:
                    print(f"Ingest API error {payload.status_code}: {payload.text[:1000]}", file=sys.stderr)
                payload.raise_for_status()
                print(f"Ingested {job['title']}: {payload.text[:250]}")
        except Exception as exc:
            print(f"Detail skipped {url}: {exc}", file=sys.stderr)
        time.sleep(0.35)
    print(f"Official pages scanned: {successful_pages}; matched listing links: {total_links}; accepted detail pages: {len(accepted)}")
    if accepted and successful_pages == 5 and all(j["is_verified"] for j in accepted):
        sync = requests.post(
            SUPABASE_URL + "/functions/v1/ingest-job",
            headers={"apikey": ANON_KEY, "Content-Type": "application/json", "x-job-radar-ingest-secret": INGEST_SECRET},
            json={"action": "sync_source", "source_name": SOURCE, "active_urls": [j["source_url"] for j in accepted], "source_scan_complete": True},
            timeout=30
        )
        if not sync.ok:
            print(f"Source sync error {sync.status_code}: {sync.text[:1000]}", file=sys.stderr)
        sync.raise_for_status()
        print("Source sync: " + sync.text[:300])


if __name__ == "__main__":
    main()
