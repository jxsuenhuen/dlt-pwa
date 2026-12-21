"""Read public ATS feeds for employers already in the Suzhou watchlist.
This discovery task only produces reviewable leads; no ingestion or notifications.
No private APIs, login, or application submission.
"""
import hashlib,json,re,time,html
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlparse,urljoin,parse_qs
from xml.etree import ElementTree as ET
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
import requests
SESSION=requests.Session()
SESSION.headers['User-Agent']='SuzhouJobRadar/1.0'
from role_filter import eligible,niche_employer

CITY=re.compile(r"\b(suzhou|kunshan|taicang|changshu|zhangjiagang)\b|苏州|昆山|太仓|常熟|张家港",re.I)
TOKEN=re.compile(r"^[a-zA-Z0-9_-]+$")
def plain(s):return BeautifulSoup(html.unescape(str(s or "")),"html.parser").get_text(" ",strip=True)
def iso(s):
    if s is None or s=="":
        return None
    if isinstance(s,(int,float)):
        # Lever exposes createdAt as Unix milliseconds; tolerate seconds too.
        stamp=s/1000 if s>100000000000 else s
        try:return datetime.fromtimestamp(stamp,timezone.utc).date().isoformat()
        except (OverflowError,OSError,ValueError):return None
    value=str(s).strip()
    try:
        parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
        return parsed.date().isoformat()
    except ValueError:
        # Validate calendar dates too; a regex alone accepts impossible dates
        # such as 2026-02-31 and would later crash stale-date review.
        # Accept a bare YYYY-MM-DD only; do not silently truncate malformed
        # suffixes (for example, 2026-12-01garbage) into a valid date.
        if len(value)!=10:
            return None
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None
def provider(url):
    u=urlparse(url); host=u.hostname or ""; parts=u.path.strip("/").split("/")
    if host in ("boards.greenhouse.io","job-boards.greenhouse.io","boards.eu.greenhouse.io","job-boards.eu.greenhouse.io"):
        region="eu" if ".eu." in host else ""
        token=parse_qs(u.query).get("for",[""])[0] if parts[0]=="embed" else parts[0]
        if token and TOKEN.fullmatch(token):return ("greenhouse",token,region)
    if host in ("jobs.lever.co","jobs.eu.lever.co") and parts and TOKEN.fullmatch(parts[0]):return ("lever",parts[0],"eu" if host=="jobs.eu.lever.co" else "")
    if re.fullmatch(r"[a-z0-9-]+\.jobs\.personio\.(com|de)",host):return ("personio",host,"")
    return None
def get(url,**kw):
    r=SESSION.get(url,timeout=30,**kw)
    r.raise_for_status()
    return r
def row(ident,title,location,desc,url,apply=None,date=None):
    return dict(ident=str(ident or ""),title=str(title or ""),location=str(location or ""),desc=plain(desc),url=url or "",apply=apply or url or "",date=iso(date))
def fetch(board):
    system,token,region=board
    if system=="greenhouse":
        base="https://boards-api.eu.greenhouse.io" if region=="eu" else "https://boards-api.greenhouse.io"
        data=get(base+"/v1/boards/"+token+"/jobs",params={"content":"true"}).json()
        if not isinstance(data.get("jobs"),list):raise ValueError("invalid Greenhouse feed")
        for j in data["jobs"]:
            yield row(j.get("id"),j.get("title"),(j.get("location") or {}).get("name"),j.get("content"),j.get("absolute_url"),date=j.get("updated_at") or j.get("first_published"))
    elif system=="lever":
        base="https://api.eu.lever.co/v0/postings/" if region=="eu" else "https://api.lever.co/v0/postings/"
        for offset in range(0,2000,100):
            data=get(base+token,params={"mode":"json","limit":100,"skip":offset}).json()
            if not isinstance(data,list):raise ValueError("invalid Lever feed")
            for j in data:
                c=j.get("categories") or {}
                loc=c.get("location") or ""
                if c.get("allLocations"):loc+=" / "+" / ".join(c["allLocations"])
                yield row(j.get("id"),j.get("text"),loc,j.get("descriptionPlain") or j.get("description"),j.get("hostedUrl"),j.get("applyUrl"),j.get("createdAt"))
            if len(data)<100:break
            time.sleep(2)
    elif system=="personio":
        root=ET.fromstring(get("https://"+token+"/xml",params={"language":"en"}).content)
        for j in root.findall(".//position"):
            ident=j.findtext("id","")
            if not ident.isdigit():continue
            desc=" ".join(x.text or "" for x in j.findall(".//jobDescription/value"))
            loc=" / ".join(x.text or "" for x in j.findall("./office")+j.findall("./additionalOffices/office"))
            yield row(ident,j.findtext("name",""),loc,desc,"https://"+token+"/job/"+ident,date=j.findtext("createdAt"))
def boards(e):
    url=e["careers"]
    direct=provider(url)
    if direct:return [direct]
    p=urlparse(url)
    robots=RobotFileParser()
    r=SESSION.get(p.scheme+"://"+p.netloc+"/robots.txt",timeout=15)
    if r.status_code==404:robots.parse([])
    elif r.ok:robots.parse(r.text.splitlines())
    else:return []
    if not robots.can_fetch("SuzhouJobRadar",url):return []
    r=get(url)
    direct=provider(r.url)
    found={direct} if direct else set()
    soup=BeautifulSoup(r.text,"html.parser")
    for a in soup.select("a[href],iframe[src],script[src]"):
        b=provider(urljoin(r.url,a.get("href") or a.get("src")))
        if b:found.add(b)
    return sorted(found)[:3]
def review_flags(description,published_date=None,today=None):
    """Surface mixed-duty and stale-date risks for human review; never auto-approve an ATS lead."""
    flags=[]
    if re.search(r"import[/ -]?export|international trade|customs|export controls|cross-border trade",description,re.I):
        flags.append("跨境贸易/进出口职责需人工确认")
    if re.search(r"finance manager|accounts payable|accounts receivable|vendor payment|financial reporting|财务|会计|应付账款|应收账款",description,re.I):
        flags.append("财务/付款职责需人工确认")
    if re.search(r"spoken English|fluent English|excellent spoken|口语|流利英语",description,re.I):
        flags.append("英语口语要求需人工确认")
    published=iso(published_date)
    if published:
        posted=date.fromisoformat(published)
        reference=today or datetime.now(timezone.utc).date()
        if posted < reference-timedelta(days=60):
            flags.append("发布日期超过60天，需重新核实是否仍在招")
    return flags

def process(e,b):
    seen=matched=0
    leads=[]
    for j in fetch(b):
        seen+=1
        if not j["ident"] or not CITY.search(j["location"]) or not eligible(j["title"],j["desc"]):continue
        if any(urlparse(j[k]).scheme!="https" or not urlparse(j[k]).hostname for k in ("url","apply")):continue
        matched+=1
        # Use established dedicated collectors for existing employers; do not duplicate their records.
        # Unreviewed employer size or ownership must never trigger a notification.
        flags=review_flags(j["desc"],j.get("date"))
        leads.append({**j,"company":e["name"],"provider":b[0],"review_status":"pending","review_flags":flags,"employer_evidence":e["evidence"]})
        print("ATS_LEAD",e["name"],b[0],j["title"],j["location"],"review_flags="+("|".join(flags) or "none"),j["url"],flush=True)
    print("ATS_SCAN",e["name"],b[0],"published",seen,"matching leads",matched,flush=True)
    return {"company":e["name"],"provider":b[0],"status":"ok","published":seen,"matched":matched,"leads":leads}
def tests():
    assert iso("2026-12-01T10:30:00Z")=="2026-12-01"
    assert iso(1796121000000)=="2026-12-01"
    assert iso("2026-02-31") is None
    assert iso("2026-13-01") is None
    assert iso("2026-12-01garbage") is None
    assert iso("2026-12-01 trailing") is None
    assert iso(None) is None
    assert review_flags("Order management","2026-02-31",date(2026,12,21))==[]
    assert provider("https://job-boards.greenhouse.io/acme/jobs/123")==("greenhouse","acme","")
    assert provider("https://boards.greenhouse.io/embed/job_board?for=acme")==("greenhouse","acme","")
    assert provider("https://job-boards.eu.greenhouse.io/acme/jobs/123")==("greenhouse","acme","eu")
    assert provider("https://jobs.eu.lever.co/acme/123")==("lever","acme","eu")
    assert provider("https://speedgoat.jobs.personio.com/job/2670489")==("personio","speedgoat.jobs.personio.com","")
    assert provider("https://example.com/jobs/lever")==None
    assert not CITY.search("Shanghai, China")
    assert CITY.search("Suzhou, China")
    assert review_flags("Order entry and delivery coordination")==[]
    mixed=review_flags("Coordinate import/export customs, accounts payable and fluent spoken English")
    assert len(mixed)==3, "mixed trade, finance and spoken-English duties must be surfaced for manual review"
    assert "发布日期超过60天，需重新核实是否仍在招" in review_flags("Order management","2026-01-01",date(2026,12,21))
    assert review_flags("Order management","2026-12-01",date(2026,12,21))==[]
if __name__=="__main__":
    tests()
    entries=json.loads((Path(__file__).resolve().parents[1]/"employers.json").read_text(encoding="utf-8"))
    report=[]
    for e in entries:
        if e.get("career_status")=="not_identified":
            print("CAREER_PAGE_PENDING",e["name"],flush=True)
            report.append({"company":e["name"],"status":"career_page_pending"})
            continue
        try:
            bs=boards(e)
            if not bs:
                print("ATS_SCAN",e["name"],"no supported public board identified",flush=True)
                report.append({"company":e["name"],"status":"no_supported_board"})
            for b in bs:
                try:report.append(process(e,b))
                except Exception as exc:
                    print("ATS_SCAN",e["name"],b[0],"unavailable",type(exc).__name__,str(exc)[:220],flush=True)
                    report.append({"company":e["name"],"provider":b[0],"status":"unavailable","error":type(exc).__name__})
                time.sleep(3)
        except Exception as exc:
            print("ATS_SCAN",e["name"],"unavailable",type(exc).__name__,str(exc)[:220],flush=True)
            report.append({"company":e["name"],"status":"unavailable","error":type(exc).__name__})
        time.sleep(3)
    from datetime import datetime,timezone
    Path("ats-discovery.json").write_text(json.dumps({"scanned_at":datetime.now(timezone.utc).isoformat(),"review_only":True,"results":report},ensure_ascii=False,indent=2),encoding="utf-8")
